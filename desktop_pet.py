"""
Clawd — 官方 Claude 像素桌宠 (Python 移植版)
=============================================
使用 clawd-desktop npm 包中的原始 GIF 素材
通过 PIL + tkinter 实现透明动画桌宠

特性:
  - 使用官方 Clawd 像素 GIF 动画
  - 16 种动画状态（待机/思考/打字/睡觉/开心/报错等）
  - 透明窗口，始终置顶
  - 可拖拽，右键关闭
  - 随机切换动画，模拟生动行为

运行:
  python desktop_pet.py
"""

import tkinter as tk
from PIL import Image, ImageTk, ImageSequence
import random
import sys
import os
import threading
import time

if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ============================================================
# 配置
# ============================================================
GIF_DIR = r"E:\nodejs\node_global\node_modules\clawd-desktop\assets\gif"

# 动画文件映射
ANIMS = {
    "idle":           "clawd-idle.gif",
    "idle_reading":   "clawd-idle-reading.gif",
    "thinking":       "clawd-thinking.gif",
    "typing":         "clawd-typing.gif",
    "building":       "clawd-building.gif",
    "happy":          "clawd-happy.gif",
    "sleeping":       "clawd-sleeping.gif",
    "error":          "clawd-error.gif",
    "juggling":       "clawd-juggling.gif",
    "sweeping":       "clawd-sweeping.gif",
    "carrying":       "clawd-carrying.gif",
    "debugger":       "clawd-debugger.gif",
    "conducting":     "clawd-conducting.gif",
    "notification":   "clawd-notification.gif",
    "annoyed":        "clawd-react-annoyed.gif",
    "double_jump":    "clawd-react-double-jump.gif",
}

# 动画分组
IDLE_ANIMS = ["idle", "idle_reading"]
WORK_ANIMS = ["thinking", "typing", "building", "debugger", "juggling", "sweeping", "carrying", "conducting"]
MOOD_ANIMS = ["happy", "error", "annoyed", "notification", "double_jump"]

# ============================================================
# GIF 帧加载器
# ============================================================
class GifAnimation:
    CHROMA = (1, 254, 1)  # 绿幕背景色 (R=1, G=254, B=1)

    def __init__(self, filepath: str, size: int = 200):
        self.frames = []
        self.durations = []
        self.size = size

        img = Image.open(filepath)
        for frame in ImageSequence.Iterator(img):
            # 每一帧贴到绿幕背景上，消掉透明黑底
            frame_rgba = frame.convert("RGBA")
            bg = Image.new("RGBA", frame_rgba.size, self.CHROMA + (255,))
            bg.paste(frame_rgba, (0, 0), frame_rgba)  # 用 alpha 通道做 mask
            bg = bg.resize((size, size), Image.LANCZOS)
            self.frames.append(ImageTk.PhotoImage(bg))
            # 帧时长
            dur = frame.info.get("duration", 100)
            if dur <= 0:
                dur = 100
            self.durations.append(dur)

        self.frame_count = len(self.frames)

    def get_frame(self, idx: int):
        return self.frames[idx % self.frame_count]

    def get_duration(self, idx: int):
        return self.durations[idx % self.frame_count]


# ============================================================
# 主桌宠窗口
# ============================================================
class ClawdPet:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Clawd")

        # 大小 — 放大到 200px
        self.SIZE = 200

        # 透明窗口 — 绿幕抠图
        self.TRANS = "#01fe01"
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", self.TRANS)
        self.root.configure(bg=self.TRANS)

        # 初始位置：左下角
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.x = 60
        self.y = sh - self.SIZE - 60
        self.root.geometry(f"{self.SIZE}x{self.SIZE}+{self.x}+{self.y}")

        # 加载所有 GIF
        self.anims: dict[str, GifAnimation] = {}
        self._load_gifs()

        # 当前动画
        self.current_anim = "idle"
        self.current_frame = 0
        self.frame_timer = 0
        self.anim_done = False  # 对于非循环动画

        # 状态机
        self.state = "idle"
        self.state_timer = random.randint(200, 400)  # 状态切换间隔
        self.idle_boredom = 0  # 无聊度

        # 拖拽
        self.dragging = False
        self.drag_dx = 0
        self.drag_dy = 0

        # Canvas
        self.canvas = tk.Canvas(
            self.root, width=self.SIZE, height=self.SIZE,
            bg=self.TRANS, highlightthickness=0, cursor="hand2",
        )
        self.canvas.pack()

        # 当前显示的图片
        self.img_on_canvas = self.canvas.create_image(
            self.SIZE // 2, self.SIZE // 2,
            image=self.anims["idle"].get_frame(0),
        )

        # 事件
        self.canvas.bind("<Button-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", lambda e: self.root.destroy())
        self.root.bind("<Control-q>", lambda e: self.root.destroy())

        # 启动
        self.running = True
        self._animate()

    def _load_gifs(self):
        """加载所有 GIF 文件"""
        for name, filename in ANIMS.items():
            path = os.path.join(GIF_DIR, filename)
            if os.path.exists(path):
                try:
                    self.anims[name] = GifAnimation(path, self.SIZE)
                except Exception as e:
                    print(f"[WARN] Failed to load {filename}: {e}")
            else:
                print(f"[WARN] GIF not found: {path}")

        if not self.anims:
            print("[FATAL] No GIFs loaded!")
            sys.exit(1)

        print(f"Loaded {len(self.anims)} animations:")
        for name, anim in self.anims.items():
            print(f"  {name}: {anim.frame_count} frames")

    def _set_anim(self, name: str):
        """切换动画"""
        if name not in self.anims:
            return
        if name == self.current_anim:
            return
        self.current_anim = name
        self.current_frame = 0
        self.frame_timer = 0
        self.anim_done = False

    def _next_frame(self):
        """推进到下一帧"""
        anim = self.anims.get(self.current_anim)
        if not anim:
            return

        self.current_frame = (self.current_frame + 1) % anim.frame_count
        if self.current_frame == 0:
            self.anim_done = True

    def _update_image(self):
        anim = self.anims.get(self.current_anim)
        if not anim:
            return
        img = anim.get_frame(self.current_frame)
        self.canvas.itemconfig(self.img_on_canvas, image=img)

    # ============================================================
    # 行为状态机
    # ============================================================
    def _ai_tick(self):
        """每 ~0.2s 调用，决策动画切换"""
        self.state_timer -= 1
        self.idle_boredom += 1

        if self.state_timer > 0:
            return

        # 根据当前状态决策下一个
        r = random.random()

        if self.state == "idle":
            if self.idle_boredom > 200 and r < 0.3:
                # 太无聊了，做个工作动画
                self.state = "working"
                self._set_anim(random.choice(WORK_ANIMS))
                self.state_timer = random.randint(80, 250)
            elif r < 0.5:
                # 换个 idle 姿势
                self._set_anim(random.choice(IDLE_ANIMS))
                self.state_timer = random.randint(150, 400)
            elif r < 0.7:
                # 心情动画
                self._set_anim(random.choice(MOOD_ANIMS))
                self.state = "mood"
                self.state_timer = random.randint(40, 100)

        elif self.state == "working":
            if r < 0.6:
                self.state = "idle"
                self._set_anim("idle")
                self.idle_boredom = 0
                self.state_timer = random.randint(200, 500)
            else:
                self._set_anim(random.choice(WORK_ANIMS))
                self.state_timer = random.randint(60, 200)

        elif self.state == "mood":
            self.state = "idle"
            self._set_anim("idle")
            self.idle_boredom = 0
            self.state_timer = random.randint(200, 400)

        elif self.state == "sleep":
            if r < 0.3:
                self.state = "idle"
                self._set_anim("idle")
                self.idle_boredom = 0
                self.state_timer = random.randint(300, 600)

    # ============================================================
    # 交互
    # ============================================================
    def _on_press(self, event):
        self.dragging = True
        self.drag_dx = event.x
        self.drag_dy = event.y
        # 被抓住时露出惊讶表情
        self.state = "mood"
        self.state_timer = 30
        if "double_jump" in self.anims:
            self._set_anim("double_jump")

    def _on_drag(self, event):
        if self.dragging:
            self.x += event.x - self.drag_dx
            self.y += event.y - self.drag_dy
            self.drag_dx = event.x
            self.drag_dy = event.y
            self.root.geometry(f"+{self.x}+{self.y}")

    def _on_release(self, event):
        self.dragging = False
        # 放下来后开心
        if "happy" in self.anims:
            self._set_anim("happy")
            self.state = "mood"
            self.state_timer = 50

    # ============================================================
    # 主循环
    # ============================================================
    _anim_tick = 0
    _ai_counter = 0

    def _animate(self):
        if not self.running:
            return

        # 帧推进
        anim = self.anims.get(self.current_anim)
        if anim:
            self.frame_timer += 33  # ~30fps
            frame_dur = anim.get_duration(self.current_frame)
            if self.frame_timer >= frame_dur:
                self.frame_timer = 0
                self._next_frame()
                self._update_image()

        # AI 决策
        self._ai_counter += 1
        if self._ai_counter >= 7:  # ~0.23s
            self._ai_counter = 0
            self._ai_tick()

        # 如果动画播放完一轮且是心情动画，切回 idle
        if self.anim_done and self.state == "mood":
            self._set_anim("idle")
            self.state = "idle"
            self.state_timer = random.randint(200, 500)
            self.idle_boredom = 0
            self.anim_done = False

        self.root.after(33, self._animate)

    def run(self):
        self.root.mainloop()

    def destroy(self):
        self.running = False
        self.root.destroy()


# ============================================================
# 入口
# ============================================================
if __name__ == "__main__":
    print("🦞 Clawd 桌宠启动中...")
    print("   素材来源: clawd-desktop v1.0.7")
    print("   拖拽移动 | 右键关闭 | Ctrl+Q 关闭")
    print()

    pet = ClawdPet()
    try:
        pet.run()
    except KeyboardInterrupt:
        pet.destroy()
