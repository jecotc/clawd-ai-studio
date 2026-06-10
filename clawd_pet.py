"""
Clawd Pet Final — 零延迟优化版
===============================
预加载翻面帧·无update_idletasks·固定气泡布局·高刷
"""
import tkinter as tk
from PIL import Image, ImageTk, ImageSequence
import random, os, sys, math

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

GIF_DIR = r'E:\nodejs\node_global\node_modules\clawd-desktop\assets\gif'
CHROMA = '#010101'; CHROMA_RGB = (1, 1, 1, 255)
SPRITE = 210; PAD = 140; BOT = 5; W = SPRITE; H = SPRITE + PAD + BOT
GROUND = H - SPRITE//2

root = tk.Tk(); root.title('Clawd')
root.overrideredirect(True)
root.attributes('-topmost', True)
root.attributes('-transparentcolor', CHROMA)
root.configure(bg=CHROMA)
SW = root.winfo_screenwidth(); SH = root.winfo_screenheight()
wx = SW - W - 30; wy = SH - H - 5
root.geometry(f'{W}x{H}+{wx}+{wy}')
cv = tk.Canvas(root, width=W, height=H, bg=CHROMA, highlightthickness=0, cursor='hand2')
cv.pack()

# ===== 预加载 GIF + 预计算翻面帧 =====
CROP = (95, 200, 205, 280)
GIF = {}

def _make_sprite(ch, flip=False):
    if flip: ch = ch.transpose(Image.FLIP_LEFT_RIGHT)
    bg = Image.new('RGBA', (SPRITE, SPRITE), CHROMA_RGB)
    bg.paste(ch, ((SPRITE-ch.width)//2, SPRITE-ch.height-2), ch)
    return ImageTk.PhotoImage(bg)

for k in ['idle','reading','thinking','typing','building','debugger',
          'juggling','sweeping','carrying','conducting','sleeping',
          'happy','doublejump','annoyed']:
    p = os.path.join(GIF_DIR, f'clawd-{k}.gif')
    if not os.path.exists(p): continue
    fs, fl, ds = [], [], []
    img = Image.open(p)
    for f in ImageSequence.Iterator(img):
        ch = f.convert('RGBA').crop(CROP)
        fs.append(_make_sprite(ch))
        fl.append(_make_sprite(ch, flip=True))
        d = f.info.get('duration', 100)
        ds.append(d if d > 0 else 100)
    GIF[k] = {'f': fs, 'fl': fl, 'd': ds, 'n': len(fs)}

# ===== 气泡：预计算文本宽度估算，避免 update_idletasks =====
# CJK 字符约 13px, ascii 约 7px — 用字符数估算
def _est_text_w(text):
    """估算文本像素宽度"""
    w = 0
    for ch in text:
        if ord(ch) > 127: w += 13
        elif ch == ' ': w += 4
        else: w += 7
    return w

# 精灵
sy = GROUND; svy = 0.0
sp_id = cv.create_image(W//2, sy, image=GIF['idle']['f'][0])

# 状态
mi, mode, anim = 0, 'idle', 'idle'
fidx, ft, facing, cd = 0, 0, 1, 0
wvx, aj = 0.0, 20
walk_x, walk_t = None, 0
MODES = ['idle','work','music','sleep']
POOL = {
    'idle':['idle','idle','reading','happy','idle'],
    'work':['typing','typing','thinking','building','debugger','sweeping','carrying'],
    'music':['conducting','juggling','happy','doublejump','conducting','juggling','happy','doublejump'],
    'sleep':['sleeping'],
}

# ===== 粒子 =====
PTS = []
def sp(text, color, sz, life, x=None, y=None):
    PTS.append({'x':x or random.randint(W//2-50,W//2+50), 'y':y or sy-random.randint(10,50),
        'vx':random.uniform(-1.2,1.2), 'vy':random.uniform(-3.5,-1),
        'life':life, 'text':text, 'color':color, 'size':sz, 'id':None})

def up_pts():
    for p in PTS[:]:
        p['x']+=p['vx']; p['y']+=p['vy']; p['life']-=1
        if p['life']<=0:
            if p['id']: cv.delete(p['id'])
            PTS.remove(p); continue
        s=max(6, int(p['size']*p['life']/40))
        if p['id']: cv.coords(p['id'], p['x'], p['y']); cv.itemconfig(p['id'], text=p['text'], font=('Segoe UI Emoji',s))
        else: p['id']=cv.create_text(p['x'],p['y'],text=p['text'],fill=p['color'],font=('Segoe UI Emoji',s),tags='pt')

# ===== 多态气泡 — 不用 update_idletasks =====
BUB_ANC = [(0,-70),(-65,-50),(65,-50),(-70,8),(70,8),(-50,60),(50,60),(0,65)]
MUSIC_SYMS = ['♪','♫','🎵','🎶','♩','♬']

BUB_M = {
    'idle':['你好~','在呢','发呆...','嗯？','好悠闲','今天不错','✨ 轻轻松松','(￣▽￣)','晒太阳中','好安静'],
    'work':['敲代码中…','别打扰！','de🐛ing','重构中','building','搬砖','编译过了！','再加feature','git push -f','CR过了'],
    'music':['🎵 好听！','节奏绝了','嗨起来！','再来一首！','沉浸中…','这bass牛','音量最大！','跟着摇~','打碟中🕺','摇头晃脑','单曲循环','颅内高潮'],
    'sleep':['zzZ...','呼...','💤','好困','ZZZZZ','梦中debug','别吵…','晚安'],
}
BUB_E = {
    'idle':['😊','✨','🌟','👋','☀️'],'work':['💻','⚡','🔧','🚀','📦'],
    'music':['🎵','🎶','🎸','🎤','💿'],'sleep':['💤','🌙','😴','⭐'],
}

def _star_poly(cx, cy, r1, r2, n=5):
    pts = []
    for i in range(n*2):
        ang = math.pi/2 + i*math.pi/n
        rad = r1 if i%2==0 else r2
        pts.extend([cx+rad*math.cos(ang), cy-rad*math.sin(ang)])
    return pts

def show_bubble():
    cv.delete('bb')
    dx, dy = random.choice(BUB_ANC)
    cx = W//2 + dx; cy = sy + dy
    emj = random.choice(BUB_E[mode])
    msg = random.choice(BUB_M[mode])
    text = f'{emj} {msg}'
    tw = _est_text_w(text)
    th = 20  # 行高
    pad = 10

    if mode == 'idle':
        _bubble_round(cx, cy, tw, th, pad, text, 'white', '#555', '#ccc')
    elif mode == 'work':
        _bubble_rounded_rect(cx, cy, tw, th, pad, text, '#1e1e2e', '#cdd6f4', '#89b4fa')
    elif mode == 'music':
        rtype = random.random()
        if rtype < 0.4:
            _bubble_round(cx, cy, tw, th, pad, text, '#ffe0e0', '#d20f39', '#e64553')
            for _ in range(3):
                nx = cx + random.randint(-50, 50)
                ny = cy + random.randint(-25, 25)
                cv.create_text(nx, ny, text=random.choice(MUSIC_SYMS),
                    fill='#e64553', font=('Segoe UI Emoji', random.randint(14,20)), tags='bb')
        elif rtype < 0.7:
            r = max(tw/2, th/2) + pad + 4
            star = _star_poly(cx, cy, r, r*0.55, 5)
            sid = cv.create_polygon(*star, fill='#ffe0e0', outline='#e64553', width=2, smooth=True, tags='bb')
            tid = cv.create_text(cx, cy, text=text, fill='#d20f39', font=('Microsoft YaHei', 13), tags='bb')
            cv.tag_lower(sid, tid)
            return  # 提前返回，不执行底部
        else:
            r = max(tw/2, th/2) + pad
            cv.create_oval(cx-r-4, cy-r-4, cx+r+4, cy+r+4, fill='#ffe0e0', outline='#e64553', width=3, tags='bb')
            cv.create_oval(cx-r+2, cy-r+2, cx+r-2, cy+r-2, fill='', outline='#e64553', width=1, tags='bb')
            cv.create_text(cx, cy, text=text, fill='#d20f39', font=('Microsoft YaHei', 13), tags='bb')
            return
    elif mode == 'sleep':
        if random.random() < 0.5:
            _bubble_cloud(cx, cy, tw, th, pad, text, '#ccd0ff', '#4c4f69', '#7287fd')
        else:
            _bubble_round(cx, cy, tw, th, pad, text, '#ccd0ff', '#4c4f69', '#7287fd')

def _draw_text_and_bg(cx, cy, text, bg, fg, bd, tw, th, pad, shape='round'):
    """统一绘制文本+背景，不触发 update_idletasks"""
    tid = cv.create_text(cx, cy, text=text, fill=fg, font=('Microsoft YaHei', 13), tags='bb')
    if shape == 'round':
        rw, rh = tw/2 + pad, th/2 + pad
        rid = cv.create_oval(cx-rw, cy-rh, cx+rw, cy+rh, fill=bg, outline=bd, width=2, tags='bb')
    elif shape == 'rect':
        rid = cv.create_rectangle(cx-tw/2-pad, cy-th/2-pad, cx+tw/2+pad, cy+th/2+pad,
            fill=bg, outline=bd, width=2, tags='bb')
    cv.tag_lower(rid, tid)

def _bubble_round(cx, cy, tw, th, pad, text, bg, fg, bd):
    _draw_text_and_bg(cx, cy, text, bg, fg, bd, tw, th, pad, 'round')

def _bubble_rounded_rect(cx, cy, tw, th, pad, text, bg, fg, bd):
    _draw_text_and_bg(cx, cy, text, bg, fg, bd, tw, th, pad, 'rect')

def _bubble_cloud(cx, cy, tw, th, pad, text, bg, fg, bd):
    pw, ph = tw/2 + pad + 4, th/2 + pad
    cv.create_oval(cx-pw, cy-ph*0.3, cx+pw, cy+ph, fill=bg, outline=bd, width=2, tags='bb')
    cv.create_oval(cx-pw*0.7, cy-ph*0.8, cx+pw*0.3, cy+ph*0.3, fill=bg, outline=bd, width=2, tags='bb')
    cv.create_oval(cx-pw*0.3, cy-ph, cx+pw*0.7, cy+ph*0.1, fill=bg, outline=bd, width=2, tags='bb')
    cv.create_text(cx, cy, text=text, fill=fg, font=('Microsoft YaHei', 13), tags='bb')

def say():
    pass  # 气泡已关闭，纯粒子反馈

# ===== 模式 =====
def set_mode(idx):
    global mi, mode, anim, fidx, ft, cd, svy
    mi = idx; mode = MODES[idx]
    svy = -(4+random.random()*6); ft = 0; pick_anim()  # 无气泡

def pick_anim():
    global anim, fidx, ft
    p = [a for a in POOL[mode] if a!=anim] or POOL[mode]
    anim = random.choice(p); fidx = 0; ft = 0

# ===== 拖拽 + 点击 =====
dragging = False; drag_start_x = 0; drag_start_wx = 0; drag_moved = False

def on_press(e):
    global dragging, drag_start_x, drag_start_wx, drag_moved
    dragging = True; drag_start_x = e.x_root; drag_start_wx = wx; drag_moved = False

def on_drag(e):
    global wx, drag_start_x, drag_start_wx, drag_moved
    if dragging:
        dx = e.x_root - drag_start_x
        if abs(dx) > 2:
            drag_moved = True
            wx = drag_start_wx + dx
            root.geometry(f'+{int(wx)}+{wy}')

def on_release(e):
    global dragging, cd, wvx
    if not dragging: return
    dragging = False
    wvx = 0  # 放下时停止自动走动
    if not drag_moved:
        # 没拖动 = 纯点击
        if cd > 0: return
        cd = 15; set_mode((mi+1)%len(MODES))
        for _ in range(10):
            sp(random.choice(['❤️','✨','💕','💖','⭐']), '#ff6b8a', random.randint(12,18), random.randint(20,45))

cv.bind('<Button-1>', on_press)
cv.bind('<B1-Motion>', on_drag)
cv.bind('<ButtonRelease-1>', on_release)
cv.bind('<Button-3>', lambda e: root.destroy())
root.bind('<Control-q>', lambda e: root.destroy())

# ===== 主循环 =====
_t = 0; NOTES = ['♪','♫','🎵','🎶','♩']; ZZZ = ['z','Z','💤','🌙']
MIN_Y = SPRITE//2 + 5

def loop():
    global _t, cd, anim, fidx, ft, facing, sy, svy, wx, wvx, aj, walk_x, walk_t, dragging
    _t += 1
    if cd > 0: cd -= 1

    # 帧 —— 无运行时计算，直接取预加载的翻转帧
    g = GIF.get(anim)
    if g:
        ft += 16  # ~60fps
        if ft >= g['d'][fidx]:
            ft = 0; fidx = (fidx+1) % g['n']
        cv.itemconfig(sp_id, image=g['fl'][fidx] if facing==-1 else g['f'][fidx])

    # 精灵垂直
    if mode != 'sleep':
        svy += 0.25; svy = min(svy, 9)
        sy += svy
        if sy >= GROUND: sy = GROUND; svy = 0
        if sy < MIN_Y: sy = MIN_Y; svy = abs(svy)*0.4
    else:
        sy += (GROUND - sy)*0.04
        svy *= 0.9
    cv.coords(sp_id, W//2, sy)

    # 水平 — 拖拽时不自动移动
    if mode != 'sleep' and not dragging:
        if walk_x is not None:
            dx = walk_x - wx
            if abs(dx) > 8:
                wvx = (1 if dx>0 else -1)*(5.5 if mode=='music' else 2.5)
                facing = 1 if dx>0 else -1
            else: walk_x = None; wvx = 0
            walk_t -= 1
            if walk_t <= 0: walk_x = None

        aj -= 1
        if aj <= 0 and sy >= GROUND-3:
            if mode == 'music':
                svy = -(5+random.random()*7); wvx = (random.random()-0.5)*6
                aj = random.randint(5, 22)
                for _ in range(5): sp(random.choice(NOTES), random.choice(['#e64553','#f4a261','#e9c46a']), random.randint(13,18), random.randint(18,35))
            elif mode == 'work' and random.random() < 0.45:
                svy = -(3+random.random()*3); wvx = (random.random()-0.5)*4
                aj = random.randint(28, 120)
            elif mode == 'idle' and random.random() < 0.3:
                svy = -(2+random.random()*2); aj = random.randint(40, 150)
            else:
                aj = random.randint(30, 150)

        if walk_x is None and random.random() < 0.04:
            walk_x = random.randint(20, SW-W-20); walk_t = random.randint(25, 90)
            facing = 1 if walk_x > wx else -1

        wvx *= 0.90
        if abs(wvx) < 0.03: wvx = 0
        if not dragging: wx += wvx
        if wx < 5: wx = 5; wvx = abs(wvx); facing = 1
        if wx > SW-W-5: wx = SW-W-5; wvx = -abs(wvx); facing = -1
    else:
        wvx *= 0.85

    root.geometry(f'+{int(wx)}+{wy}')

    # 粒子
    if mode == 'music' and _t % 3 == 0:
        sp(random.choice(NOTES), random.choice(['#e64553','#f4a261','#e9c46a']), random.randint(12,18), random.randint(18,35))
    if mode == 'sleep' and _t % 8 == 0:
        sp(random.choice(ZZZ), '#7c8cf8', random.randint(16,24), random.randint(22,55))
    up_pts()

    # AI
    if _t % 4 == 0 and mode != 'sleep' and random.random() < 0.07: pick_anim()
    # 自动冒泡已关闭

    root.after(16, loop)

loop(); root.mainloop()
