"""
网页版 AI 聊天机器人 — Flask 后端
=================================
这个文件是"服务器"：负责接收网页发来的消息，转交给 AI，再把回复返回给网页。

运行方法：
    .\venv\Scripts\python.exe web_chat.py
然后打开浏览器访问 http://127.0.0.1:5000
"""

from flask import Flask, render_template, request, jsonify
from openai import OpenAI
from dotenv import load_dotenv
import os

# === 加载配置 ===
load_dotenv()
client = OpenAI(
    api_key=os.getenv("API_KEY"),
    base_url=os.getenv("API_BASE_URL"),
)
model_name = os.getenv("MODEL_NAME")

# === 创建 Flask 应用 ===
app = Flask(__name__)
# 让 Flask 每次都从硬盘读模板（不然改完 HTML 刷新还是旧的）
app.config["TEMPLATES_AUTO_RELOAD"] = True

# === 路由 1：主页 ===
# 当用户访问 http://127.0.0.1:5000 时，返回网页
@app.route("/")
def index():
    # 强制浏览器不缓存，每次刷新都拿最新版
    from flask import make_response
    resp = make_response(render_template("index.html"))
    resp.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp

# === 路由 2：聊天 API ===
# 当网页发送聊天消息时调用（用 POST 方式）
@app.route("/chat", methods=["POST"])
def chat():
    # 从请求里取出用户发的消息
    data = request.get_json()
    user_message = data.get("message", "")
    messages = data.get("messages", [])

    # 如果前端没传历史，自己组一个
    if not messages:
        messages = [{"role": "system", "content": "你是一个友好的AI助手，用中文回复，简洁清晰。"}]

    # 把用户消息加进去
    messages.append({"role": "user", "content": user_message})

    try:
        # 调用 AI
        response = client.chat.completions.create(
            model=model_name,
            messages=messages,
            max_tokens=4096,
            temperature=0.7,
        )

        ai_text = response.choices[0].message.content

        # 返回 JSON 给网页
        return jsonify({
            "success": True,
            "reply": ai_text,
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e),
        })

# === 启动服务 ===
if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("  网页版 AI 聊天已启动！")
    print(f"  在浏览器打开: http://127.0.0.1:5000")
    print("=" * 50 + "\n")
    # host="0.0.0.0" 允许局域网其他设备访问
    # port=5000 是端口号
    # debug=True 代码改了自动重启
    app.run(host="0.0.0.0", port=5000, debug=False)
