"""
千问-百炼 → Obsidian 桥接器
============================
功能:
  1. 调用百炼 API (通义千问) 生成文本/代码
  2. 自动提取 Python 代码 → 试运行 → 报错自动修复
  3. 所有对话内容自动写入 Obsidian 每日日志

用法:
  python qwen_bridge.py "你的问题"
  python qwen_bridge.py --code "写一个排序算法"   # 自动验证代码
  python qwen_bridge.py --log-only "手动记录的内容"  # 只记日志不调API
"""

import os
import sys
import re
import json
import subprocess
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

# ============================================================
# 配置
# ============================================================
API_KEY = os.getenv("DASHSCOPE_API_KEY")
VAULT_DIR = Path(r"D:\Building-Intelligence-V0\Building-Intelligence-V0")
MODEL = "qwen-plus"  # qwen-turbo(快) / qwen-plus(均衡) / qwen-max(强)

# 北京时间
CST = timezone(timedelta(hours=8))

# ============================================================
# 1. 千问调用
# ============================================================
def call_qwen(prompt: str, system: str = None, max_tokens: int = 4096) -> dict:
    """调用千问，返回 {success, content, usage, error}"""
    if not API_KEY:
        return {"success": False, "error": "环境变量 DASHSCOPE_API_KEY 未设置"}

    from dashscope import Generation

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    try:
        response = Generation.call(
            model=MODEL,
            messages=messages,
            max_tokens=max_tokens,
            result_format="message",
        )
        if response.status_code == 200:
            return {
                "success": True,
                "content": response.output.choices[0].message.content,
                "usage": {
                    "input": response.usage.input_tokens,
                    "output": response.usage.output_tokens,
                },
            }
        else:
            return {"success": False, "error": f"API {response.status_code}: {response.message}"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================
# 2. Python 代码提取 & 验证
# ============================================================
def extract_python(text: str) -> list[str]:
    """从 AI 回复中提取所有 Python 代码块"""
    return re.findall(r"```python\s*\n(.*?)```", text, re.DOTALL)


def run_python(code: str, timeout: int = 30) -> dict:
    """在临时文件里运行 Python 代码，返回 {ok, stdout, stderr}"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(code)
        tmp = Path(f.name)

    try:
        r = subprocess.run(
            [sys.executable, str(tmp)],
            capture_output=True, text=True, timeout=timeout,
        )
        return {
            "ok": r.returncode == 0,
            "stdout": r.stdout.strip(),
            "stderr": r.stderr.strip(),
            "returncode": r.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": "执行超时 (>{timeout}s)", "returncode": -1}
    finally:
        tmp.unlink(missing_ok=True)


def validate_and_fix(code: str, original_prompt: str, max_retries: int = 2) -> dict:
    """跑代码 → 报错就问千问要修复 → 再跑 → 直到通过或耗尽次数"""
    results = []
    current_code = code

    for attempt in range(max_retries + 1):
        result = run_python(current_code)
        result["attempt"] = attempt + 1
        results.append(result)

        if result["ok"]:
            return {"final_code": current_code, "ok": True, "attempts": results}

        if attempt < max_retries:
            fix_prompt = (
                f"以下 Python 代码运行报错，请只输出修复后的完整代码（不要解释）：\n\n"
                f"原始需求：{original_prompt}\n\n"
                f"代码：\n```python\n{current_code}\n```\n\n"
                f"报错：\n{result['stderr'] or result['stdout']}\n"
            )
            fix_resp = call_qwen(fix_prompt, system="你是Python专家，只输出修复后的代码，不要解释。")
            if fix_resp["success"]:
                extracted = extract_python(fix_resp["content"])
                current_code = extracted[0] if extracted else fix_resp["content"]

    return {"final_code": current_code, "ok": False, "attempts": results}


# ============================================================
# 3. Obsidian 写入
# ============================================================
def today_log_path() -> Path:
    today = datetime.now(CST).strftime("%Y-%m-%d")
    return VAULT_DIR / f"{today}.md"


def qwen_log_path() -> Path:
    return VAULT_DIR / "千问学习记录.md"


def append_to_daily_log(section: str, content: str):
    """往今日日志的指定段落追加内容"""
    path = today_log_path()
    now = datetime.now(CST).strftime("%H:%M")

    if not path.exists():
        path.write_text(f"# {datetime.now(CST).strftime('%Y-%m-%d')} 工作日志\n\n", encoding="utf-8")

    text = path.read_text(encoding="utf-8")

    # 找 section 位置, 在段落末尾追加
    marker = f"## {section}"
    if marker not in text:
        # 追加新段落
        text += f"\n{marker}\n"
    text += f"\n- `{now}` — {content}"

    path.write_text(text, encoding="utf-8")


def append_to_qwen_log(date_str: str, content: str):
    """往千问学习记录的指定日期追加"""
    path = qwen_log_path()
    if not path.exists():
        path.write_text("# 千问 Qwen 学习记录\n\n", encoding="utf-8")

    text = path.read_text(encoding="utf-8")
    marker = f"## {date_str}"
    if marker not in text:
        text += f"\n{marker}\n"
    text += f"- {content}\n"
    path.write_text(text, encoding="utf-8")


# ============================================================
# 4. 主流程
# ============================================================
def ask_qwen(prompt: str, validate_code: bool = True, system: str = None) -> dict:
    """
    问千问，结果自动记 Obsidian
    如果回答包含 Python 代码 → 自动验证/修复
    """
    today = datetime.now(CST).strftime("%Y-%m-%d")
    now = datetime.now(CST).strftime("%H:%M")

    # 调用千问
    resp = call_qwen(prompt, system=system)
    if not resp["success"]:
        append_to_daily_log("🧠 千问 Qwen", f"[错误] {resp['error']}")
        return resp

    content = resp["content"]
    code_blocks = extract_python(content)

    # 记录日志
    summary = prompt[:60].replace("\n", " ") + ("..." if len(prompt) > 60 else "")
    tokens = resp.get("usage", {})
    log_entry = f"提问：{summary} | tokens: in={tokens.get('input','?')} out={tokens.get('output','?')}"
    append_to_daily_log("🧠 千问 Qwen", log_entry)
    append_to_qwen_log(today, log_entry)

    # 如果有代码 → 自动验证
    validation_result = None
    if code_blocks and validate_code:
        append_to_daily_log("🧠 千问 Qwen", f"检测到 {len(code_blocks)} 段 Python 代码，自动验证...")

        main_code = code_blocks[0]  # 取第一段
        val = validate_and_fix(main_code, prompt)
        validation_result = val

        if val["ok"]:
            status = f"✅ 代码通过验证（第{len(val['attempts'])}次尝试）"
        else:
            last_err = val["attempts"][-1].get("stderr", "未知错误")[:100]
            status = f"❌ 代码验证失败：{last_err}"

        append_to_daily_log("🧠 千问 Qwen", status)
        append_to_qwen_log(today, status)

    return {
        "success": True,
        "content": content,
        "usage": resp.get("usage"),
        "code_blocks": code_blocks,
        "validation": validation_result,
    }


# ============================================================
# CLI 入口
# ============================================================
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="千问-Bridge：调千问 + 验证代码 + 写Obsidian日志")
    parser.add_argument("prompt", nargs="?", help="向千问提问的内容")
    parser.add_argument("--code", action="store_true", default=True, help="自动验证代码")
    parser.add_argument("--no-code", action="store_false", dest="code", help="不验证代码")
    parser.add_argument("--log-only", metavar="TEXT", help="只写日志，不调API")
    parser.add_argument("--system", help="system prompt")

    args = parser.parse_args()

    if args.log_only:
        today = datetime.now(CST).strftime("%Y-%m-%d")
        append_to_daily_log("🧠 千问 Qwen", args.log_only)
        append_to_qwen_log(today, args.log_only)
        print(f"✅ 已写入 Obsidian 日志: {args.log_only}")
        sys.exit(0)

    if not args.prompt:
        parser.print_help()
        sys.exit(1)

    if not API_KEY:
        print("[X] 错误：环境变量 BAILIAN_API_KEY 未设置")
        print("    请先设置: set BAILIAN_API_KEY=your-key")
        sys.exit(1)

    print(f"\n🧠 向千问({MODEL})提问...\n")
    result = ask_qwen(args.prompt, validate_code=args.code, system=args.system)

    if result["success"]:
        print(result["content"])
        if result.get("validation"):
            val = result["validation"]
            status = "✅ 通过" if val["ok"] else f"❌ 失败 ({len(val['attempts'])}次尝试)"
            print(f"\n---\n🔧 代码验证: {status}")
            if not val["ok"]:
                print(f"   最终代码:\n{val['final_code'][:300]}")
    else:
        print(f"[X] 调用失败: {result['error']}")
