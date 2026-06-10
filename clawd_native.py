"""
Clawd Native — 真正的透明像素桌宠
=================================
Win32 API 实现 UpdateLayeredWindow 原生透明窗口
GIF 帧动画 · 无绿幕 · 无黑底 · 真透明

特性:
  - UpdateLayeredWindow 逐像素 alpha
  - 200px 大尺寸
  - 自由走动、跳、睡觉、敲代码、思考、跳舞
  - 点击互动，随机冒泡
  - 模拟一天生活节奏

运行:
  python clawd_native.py
"""

import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageSequence
import random
import sys
import os
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import threading
import time
import math

# ============================================================
# Win32 API 定义
# ============================================================
user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

WS_EX_LAYERED = 0x80000
WS_EX_TOPMOST = 0x00008
WS_EX_TOOLWINDOW = 0x00080
WS_POPUP = 0x80000000
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
VK_LBUTTON = 0x01
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_MOUSEMOVE = 0x0200
WM_RBUTTONUP = 0x0205
WM_DESTROY = 0x0002
WM_QUIT = 0x0012

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]

class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", wintypes.BYTE),
        ("BlendFlags", wintypes.BYTE),
        ("SourceConstantAlpha", wintypes.BYTE),
        ("AlphaFormat", wintypes.BYTE),
    ]

class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]

class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", POINT),
    ]

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.DefWindowProcW.restype = ctypes.c_long
user32.GetSystemMetrics.restype = ctypes.c_int

# ============================================================
# GIF 素材
# ============================================================
GIF_DIR = r"E:\nodejs\node_global\node_modules\clawd-desktop\assets\gif"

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

IDLE_ANIMS = ["idle", "idle_reading"]
WORK_ANIMS = ["typing", "building", "debugger", "thinking", "sweeping", "carrying", "juggling"]
REACT_ANIMS = ["happy", "annoyed", "notification", "double_jump"]

# 一天节奏
# 早上 8-12: 敲代码/思考
# 中午 12-14: 闲逛/躺平
# 下午 14-18: 干活（打字/建筑/调试）
# 傍晚 18-20: 放松（杂耍/指挥）
# 晚上 20-24: 打瞌睡/睡觉

# ============================================================
# 帧缓存
# ============================================================
class GifCache:
    """把 GIF 所有帧转成 BGRA 字节数组缓存"""
    def __init__(self, filepath: str, size: int):
        self.size = size
        self.frames_raw = []  # list of bytes (BGRA)
        self.durations = []

        img = Image.open(filepath)
        for frame in ImageSequence.Iterator(img):
            rgba = frame.convert("RGBA").resize((size, size), Image.LANCZOS)
            # RGBA → BGRA
            r, g, b, a = rgba.split()
            bgra = Image.merge("RGBA", (b, g, r, a))
            self.frames_raw.append(bgra.tobytes())
            dur = frame.info.get("duration", 100)
            if dur <= 0:
                dur = 100
            self.durations.append(dur)

        self.frame_count = len(self.frames_raw)

    def get_raw(self, idx: int):
        return self.frames_raw[idx % self.frame_count]

    def get_duration(self, idx: int):
        return self.durations[idx % self.frame_count]


# ============================================================
# 气泡 renderer（用 PIL 画）
# ============================================================
BUBBLE_FONT = None  # 用默认

def render_bubble(text: str) -> bytes | None:
    """生成气泡的 BGRA 数据，返回 (data, w, h)"""
    if not text:
        return None
    from PIL import ImageDraw, ImageFont

    # 估算大小
    font_size = 24
    try:
        font = ImageFont.truetype("msyh.ttc", font_size)
    except:
        try:
            font = ImageFont.truetype("simhei.ttf", font_size)
        except:
            font = ImageFont.load_default()

    # 测量文本
    dummy = Image.new("RGBA", (1, 1))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0] + 24
    th = bbox[3] - bbox[1] + 20

    img = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # 圆角矩形背景
    draw.rounded_rectangle([2, 2, tw - 2, th - 2], radius=14, fill=(255, 255, 255, 220), outline=(200, 200, 210, 180), width=2)
    draw.text((12, 8), text, font=font, fill=(40, 40, 50))

    # RGBA → BGRA
    r, g, b, a = img.split()
    bgra = Image.merge("RGBA", (b, g, r, a))
    return bgra.tobytes(), tw, th


# ============================================================
# Native Window 桌宠
# ============================================================
class ClawdNative:
    def __init__(self):
        self.SIZE = 200

        # 位置 / 速度
        sw = user32.GetSystemMetrics(0)  # SM_CXSCREEN
        sh = user32.GetSystemMetrics(1)  # SM_CYSCREEN
        self.screen_w = sw
        self.screen_h = sh
        self.x = sw * 0.3  # 从屏幕 30% 处开始
        self.y = sh - self.SIZE - 80
        self.vx = 0.0
        self.vy = 0.0
        self.grounded = False
        self.ground_y = sh - self.SIZE - 80

        # 动画
        self.anims: dict[str, GifCache] = {}
        self._load_all()
        self.current_anim = "idle"
        self.current_frame = 0
        self.frame_timer = 0

        # 状态机
        self.state = "idle"         # idle / work / sleep / react / wander
        self.state_timer = random.randint(200, 400)
        self.boredom = random.randint(0, 100)
        self.walk_dir = 1           # 1=右 -1=左
        self.facing = 1             # 朝向
        self.bounce_timer = 0
        self.idle_since = 0

        # 气泡
        self.bubble_text = ""
        self.bubble_timer = 0

        # 一天节奏
        self._daily_rhythm()

        # 创建窗口
        self._create_window()

        # 帧循环线程
        self.running = True
        self.thread = threading.Thread(target=self._main_loop, daemon=True)
        self.thread.start()

    def _daily_rhythm(self):
        """根据当前时间设定初始状态"""
        now = time.localtime()
        h = now.tm_hour
        if 8 <= h < 12:
            self.state = "work"
            self.state_timer = random.randint(300, 600)
        elif 12 <= h < 14:
            self.state = "wander"
            self.state_timer = random.randint(200, 400)
        elif 14 <= h < 18:
            self.state = "work"
            self.state_timer = random.randint(400, 800)
        elif 18 <= h < 20:
            self.state = "idle"
            self.boredom = 150
        elif 20 <= h or h < 7:
            self.state = "sleep"
            self.state_timer = 99999

    def _load_all(self):
        for name, fn in ANIMS.items():
            path = os.path.join(GIF_DIR, fn)
            if os.path.exists(path):
                self.anims[name] = GifCache(path, self.SIZE)

    # ============================================================
    # Win32 窗口
    # ============================================================
    def _create_window(self):
        hinst = kernel32.GetModuleHandleW(None)

        wc = ctypes.create_unicode_buffer(256)
        cls_name = "ClawdPetWindow"
        wc.value = cls_name

        # 注册窗口类
        class WNDCLASSW(ctypes.Structure):
            _fields_ = [
                ("style", wintypes.UINT),
                ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE),
                ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HCURSOR),
                ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR),
                ("lpszClassName", wintypes.LPCWSTR),
            ]

        self._wndproc = WNDPROC(self._win_proc)
        wndclass = WNDCLASSW()
        wndclass.style = 0
        wndclass.lpfnWndProc = ctypes.cast(self._wndproc, ctypes.c_void_p)
        wndclass.hInstance = hinst
        wndclass.hCursor = user32.LoadCursorW(None, 32512)  # IDC_ARROW
        wndclass.lpszClassName = cls_name
        user32.RegisterClassW(ctypes.byref(wndclass))

        ex_style = WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW
        self.hwnd = user32.CreateWindowExW(
            ex_style,
            cls_name,
            "Clawd",
            WS_POPUP,
            int(self.x), int(self.y),
            self.SIZE, self.SIZE,
            None, None, hinst, None,
        )

        user32.ShowWindow(self.hwnd, 1)  # SW_SHOWNORMAL
        user32.UpdateWindow(self.hwnd)

    def _win_proc(self, hwnd, msg, wparam, lparam):
        if msg == WM_LBUTTONDOWN:
            threading.Thread(target=self._on_click, daemon=True).start()
            return 0
        elif msg == WM_RBUTTONUP:
            self._on_right_click()
            return 0
        elif msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _on_click(self):
        """点击反应"""
        # 随机反应动画
        self._switch_anim(random.choice(REACT_ANIMS))
        self.state = "react"
        self.bounce_timer = 15
        self.vy = -8
        self.grounded = False

        # 气泡
        bubbles = [
            "你好呀！👋", "怎么了？", "我在忙呢~", "嘻嘻",
            "别戳我！", "嘿嘿", "要帮忙吗？",
            "今天过得怎么样？", "Claude 在此！",
            "敲代码中...", "zzZ... 嗯？",
            "又要我干嘛？", "❤️", "✨",
        ]
        self._say(random.choice(bubbles))

    def _on_right_click(self):
        """右键退出"""
        self.running = False
        user32.PostQuitMessage(0)

    def _switch_anim(self, name: str):
        if name in self.anims and name != self.current_anim:
            self.current_anim = name
            self.current_frame = 0
            self.frame_timer = 0

    def _say(self, text: str):
        self.bubble_text = text
        self.bubble_timer = 150  # ~5s

    # ============================================================
    # 更新窗口 — UpdateLayeredWindow
    # ============================================================
    def _update_window(self):
        anim = self.anims.get(self.current_anim)
        if not anim:
            return

        raw = anim.get_raw(self.current_frame)
        w = h = self.SIZE

        # 如果面朝左，水平翻转
        if self.facing == -1:
            img = Image.frombuffer("RGBA", (w, h), raw, "raw", "BGRA")
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
            r, g, b, a = img.split()
            flipped = Image.merge("RGBA", (b, g, r, a))
            raw = flipped.tobytes()

        # 气泡叠加
        bubble_data = None
        if self.bubble_text and self.bubble_timer > 0:
            bubble_data = render_bubble(self.bubble_text)

        if bubble_data:
            b_data, bw, bh = bubble_data
            # 气泡在头顶上方
            bx = 0
            by = 0
            # 创建大盘画布
            big_w = max(w, bw)
            big_h = h + bh + 10
            big = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
            pet_img = Image.frombuffer("RGBA", (w, h), raw, "raw", "BGRA")
            big.paste(pet_img, (big_w // 2 - w // 2, bh + 10), pet_img)
            bubble_img = Image.frombuffer("RGBA", (bw, bh), b_data, "raw", "BGRA")
            big.paste(bubble_img, (big_w // 2 - bw // 2, 0), bubble_img)
            r, g, b, a = big.split()
            final = Image.merge("RGBA", (b, g, r, a))
            final_raw = final.tobytes()
            final_w, final_h = big_w, big_h
            ox = int(self.x) - (big_w - w) // 2
            oy = int(self.y) - bh - 10
        else:
            final_raw = raw
            final_w = w
            final_h = h
            ox = int(self.x)
            oy = int(self.y)

        # Create compatible DC + bitmap
        hdc_screen = user32.GetDC(None)
        hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
        hbm = gdi32.CreateCompatibleBitmap(hdc_screen, final_w, final_h)

        # Fill bitmap with raw BGRA data
        # ... actually, CreateCompatibleBitmap doesn't take pixel data directly.
        # We need CreateDIBSection.
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = final_w
        bmi.biHeight = final_h
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0  # BI_RGB

        ppv_bits = ctypes.c_void_p()
        hbm = gdi32.CreateDIBSection(
            hdc_mem, ctypes.byref(bmi), 0,
            ctypes.byref(ppv_bits), None, 0,
        )

        # Copy pixel data
        ctypes.memmove(ppv_bits, final_raw, len(final_raw))

        old_bmp = gdi32.SelectObject(hdc_mem, hbm)

        # UpdateLayeredWindow
        blend = BLENDFUNCTION()
        blend.BlendOp = AC_SRC_OVER
        blend.SourceConstantAlpha = 255
        blend.AlphaFormat = AC_SRC_ALPHA

        pt_src = POINT(0, 0)
        pt_dst = POINT(ox, oy)
        size = wintypes.SIZE(final_w, final_h)

        user32.UpdateLayeredWindow(
            self.hwnd, hdc_screen, ctypes.byref(pt_dst),
            ctypes.byref(size), hdc_mem, ctypes.byref(pt_src),
            0, ctypes.byref(blend), ULW_ALPHA,
        )

        gdi32.SelectObject(hdc_mem, old_bmp)
        gdi32.DeleteObject(hbm)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(None, hdc_screen)

    # ============================================================
    # 行为 AI
    # ============================================================
    def _ai_tick(self):
        self.state_timer -= 1
        self.boredom += 1

        if self.state_timer > 0:
            return

        r = random.random()

        if self.state == "idle":
            # 无聊→做事
            if self.boredom > 300:
                self.state = "work"
                self._switch_anim(random.choice(WORK_ANIMS))
                self.state_timer = random.randint(150, 400)
            elif r < 0.3:
                # 出去走走
                self.state = "wander"
                self.walk_dir = random.choice([-1, 1])
                self.facing = self.walk_dir
                self.vx = self.walk_dir * random.uniform(2, 5)
                self.vy = -random.uniform(3, 7)
                self.grounded = False
                self.state_timer = random.randint(60, 200)
            elif r < 0.5:
                self._switch_anim(random.choice(IDLE_ANIMS))
                self.state_timer = random.randint(150, 400)

        elif self.state == "work":
            if r < 0.5:
                self.state = "idle"
                self.boredom = 0
                self._switch_anim("idle")
                self.state_timer = random.randint(100, 300)
            else:
                self._switch_anim(random.choice(WORK_ANIMS))
                self.state_timer = random.randint(100, 300)

        elif self.state == "wander":
            if self.grounded and abs(self.vx) < 1:
                self.state = "idle"
                self._switch_anim("idle")
                self.state_timer = random.randint(100, 300)

        elif self.state == "react":
            self.state = "idle"
            self.boredom = 0
            self._switch_anim("idle")
            self.state_timer = random.randint(200, 400)

        elif self.state == "sleep":
            if self.boredom > 600 and r < 0.1:
                # 翻个身
                pass
            # 大部分时间继续睡

    # ============================================================
    # 物理
    # ============================================================
    def _physics(self):
        GRAVITY = 0.5
        FRICTION = 0.94
        MAX_VX = 8.0

        if self.state == "sleep":
            self.vx *= 0.8
            self.vy *= 0.8
        else:
            self.vy += GRAVITY

        self.vy = min(self.vy, 15)
        self.vx = max(-MAX_VX, min(self.vx, MAX_VX))

        self.x += self.vx
        self.y += self.vy

        # 地面
        if self.y >= self.ground_y:
            self.y = self.ground_y
            if self.vy > 2 and self.state != "sleep":
                self.bounce_timer = 6  # 落地弹跳
            self.vy = 0
            self.vx *= FRICTION
            if abs(self.vx) < 0.1:
                self.vx = 0
            self.grounded = True
        else:
            self.grounded = False

        # 反弹动画（模拟 GIF 弹跳）
        if self.bounce_timer > 0:
            self.bounce_timer -= 1
            bounce_offset = int(4 * math.sin(self.bounce_timer * 1.2))
            self.y += bounce_offset

        # 屏幕边界
        margin = 20
        if self.x < margin:
            self.x = margin
            self.vx = abs(self.vx) * 0.3
            self.walk_dir = 1
            self.facing = 1
        elif self.x > self.screen_w - self.SIZE - margin:
            self.x = self.screen_w - self.SIZE - margin
            self.vx = -abs(self.vx) * 0.3
            self.walk_dir = -1
            self.facing = -1

    # ============================================================
    # 主循环
    # ============================================================
    def _main_loop(self):
        tick = 0
        while self.running:
            st = time.perf_counter()

            # 物理
            self._physics()

            # 帧推进
            anim = self.anims.get(self.current_anim)
            if anim:
                self.frame_timer += 33
                if self.frame_timer >= anim.get_duration(self.current_frame):
                    self.frame_timer = 0
                    self.current_frame = (self.current_frame + 1) % anim.frame_count

            # AI 决策 (每 8 帧)
            tick += 1
            if tick % 8 == 0:
                self._ai_tick()

            # 气泡计时
            if self.bubble_timer > 0:
                self.bubble_timer -= 1

            # 如果 wander 但已经在 idle，重置
            if self.state == "wander" and self.grounded and abs(self.vx) < 0.5 and self.state_timer <= 0:
                self.state = "idle"

            # 一天节奏检查 (每 300 帧 ~10s)
            if tick % 300 == 0:
                self._daily_rhythm()

            # 渲染
            self._update_window()

            # 帧率控制 ~30fps
            elapsed = time.perf_counter() - st
            sleep_time = max(0.001, 0.033 - elapsed)
            time.sleep(sleep_time)

            # 消息泵
            msg = MSG()
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):  # PM_REMOVE
                if msg.message == WM_QUIT:
                    self.running = False
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))

        user32.DestroyWindow(self.hwnd)


# ============================================================
# 入口
# ============================================================
if __name__ == "__main__":
    print("Clawd Native starting...")
    print("  UpdateLayeredWindow · True Transparent · 200px")
    print("  Click to interact | Right-click to exit")
    print("  He codes, thinks, walks, sleeps on his own!")
    print()

    pet = ClawdNative()

    # 打开一个 tk 消息循环让窗口活着
    # (实际上 main_loop 线程已经接管了消息泵)
    try:
        while pet.running:
            time.sleep(0.1)
    except KeyboardInterrupt:
        pet.running = False
