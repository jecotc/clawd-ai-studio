"""
AI 聊天机器人 — 你的第一个 Python 项目
======================================

这个程序做的事情：
  1. 读取你的输入
  2. 发给 AI（默认 DeepSeek，可换其他）
  3. 把 AI 的回答打印出来
  4. 循环，直到你输入 "exit" 退出

运行方法：
  在终端输入：python main.py

支持的服务商（换哪个改 .env 里的 API_BASE_URL 就行）：
  - DeepSeek    https://api.deepseek.com       (推荐，便宜好用)
  - 通义千问     https://dashscope.aliyuncs.com
  - 智谱 GLM    https://open.bigmodel.cn
  - 月之暗面     https://api.moonshot.cn
  - 零一万物     https://api.lingyiwanwu.com
"""

# ============================================================
# 第一部分：导入库
# ------------------------------------------------------------
# "import" = 把别人写好的代码拿过来直接用

import os
import sys                          # 控制终端的
from dotenv import load_dotenv      # 从 .env 文件里读配置
from openai import OpenAI           # AI 的 Python SDK

# === 修 Windows 终端编码 ===
# Windows 中文系统默认 GBK，不支持 emoji
# 这行强制切成 UTF-8，就不会报错了
sys.stdout.reconfigure(encoding="utf-8")

# ============================================================
# 第二部分：加载配置
# ============================================================

load_dotenv()

api_key = os.getenv("API_KEY")
base_url = os.getenv("API_BASE_URL")
model_name = os.getenv("MODEL_NAME")

# 安全检查
if not api_key or api_key == "your_api_key_here":
    print("[X] 错误：请先在 .env 文件里填入你的 API Key")
    print()
    print("    如果你还没有 Key：")
    print("    1. 打开 https://platform.deepseek.com")
    print("    2. 注册账号（手机号就行）")
    print("    3. 左侧菜单 -> API Keys -> 创建新的 API Key")
    print("    4. 把 key 粘贴到 .env 文件里")
    print("    5. 充 10 块钱够你用很久")
    print()
    exit(1)

# 创建 AI 客户端
client = OpenAI(
    api_key=api_key,
    base_url=base_url,
)

# ============================================================
# 第三部分：聊天逻辑
# ============================================================

def chat():
    """主聊天循环"""

    print("\n" + "=" * 50)
    print(f"[AI] 聊天机器人已就绪")
    print(f"   服务商: {base_url}")
    print(f"   模型: {model_name}")
    print(f"   输入 'exit' 或 'quit' 退出")
    print("=" * 50 + "\n")

    # 消息历史（列表里装字典）
    # role: system(设定性格) / user(你说的) / assistant(AI说的)
    messages = [
        {
            "role": "system",
            "content": "你是一个友好的AI助手。请用中文回复，回答简洁清晰。"
        }
    ]

    while True:
        user_input = input("[你] ")

        # 退出
        if user_input.lower() in ["exit", "quit", "退出"]:
            print("[AI] 再见！")
            break

        # 空输入跳过
        if not user_input.strip():
            continue

        # 把你的话加到历史
        messages.append({"role": "user", "content": user_input})

        # 调用 AI
        print("[AI] 思考中...", end="\r")

        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=messages,
                max_tokens=4096,
                temperature=0.7,
            )

            ai_text = response.choices[0].message.content

            # 擦掉"思考中"，打印回复
            print("\r" + " " * 30 + "\r", end="")
            print(f"[AI] {ai_text}\n")

            # 把 AI 的回复也加到历史（让 AI 记得说过的话）
            messages.append({"role": "assistant", "content": ai_text})

        except Exception as e:
            print(f"\n[X] 出错了: {e}")
            print("   检查: 网络? API Key? 账户余额?")
            # 把有问题的 user 消息删掉，避免卡死
            messages.pop()

# ============================================================
# 第四部分：程序入口
# ============================================================

if __name__ == "__main__":
    chat()
