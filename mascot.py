# Desktop mascot for doomscroll mode, a Codex-pet clone. Click it to pick a feed or character; drag it anywhere.
# It shows what Claude is doing (fed by doomscroll.py's hooks), says when Claude needs you, cheers when Claude is
# done. Start it with: pythonw mascot.py (or /pet in Claude; it also starts with each Claude session).
import ctypes, glob, json, math, os, sys, threading, time, tkinter as tk
from PIL import Image, ImageTk

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'state.json')   # shared with doomscroll.py
sys.path.insert(0, HERE)
from doomscroll import MAC, MASCOT_PID, bring_back, stop_feeds
# Sprite pets: pets/<id>/pet.json + spritesheet.webp, 8 cols x 9 rows of 192x208 frames, one action per row.
# The rows are Codex's states; row per mood (frames per second).
PETS = {os.path.basename(os.path.dirname(p)): json.load(open(p, encoding='utf8'))
        for p in sorted(glob.glob(os.path.join(HERE, 'pets', '*', 'pet.json')))}
ROWS = {'idle': (0, 6), 'right': (1, 12), 'left': (2, 12), 'wave': (3, 6), 'done': (4, 8), 'failed': (5, 8),
        'waiting': (6, 6), 'run': (7, 10), 'review': (8, 6)}
CLASSIC = {'run': 'work', 'review': 'work', 'done': 'done'}   # the drawn 小橘 has fewer looks
FW, FH, SW, SH = 192, 208, 166, 180   # frame size in the sheet, size on screen
frames = {}                           # (pet, mood) -> list of PhotoImage
FEEDS = ['douyin', 'tiktok', 'reels', 'all', 'off']
# Everything the mascot says, per language (state.json "lang"; doomscroll.py has the matching tool verbs).
T = {'zh': {'douyin': '抖音', 'tiktok': 'TikTok', 'reels': 'Reels', 'all': '三个一起', 'off': '不刷（休息）',
            'badge_off': '不刷', 'failed': '出错了…', 'waiting': '等你确认！', 'done': '跑完啦！', 'hi': '嗨～',
            'scroll': '刷刷刷', 'pets': '换角色', 'classic': '小橘（原版）', 'back': '回到 Claude 窗口',
            'quit': '退出吉祥物', 'lang': '语言', 'zh': '中文', 'en': '英文',
            'claude-crab': 'Claude 小螃蟹', 'deepseek': 'deepseek 酱', 'shinchan': '蜡笔小新', 'wangcai': '旺财'},
     'en': {'douyin': 'Douyin', 'tiktok': 'TikTok', 'reels': 'Reels', 'all': 'All three', 'off': 'No scrolling',
            'badge_off': 'Off', 'failed': 'Oops, error…', 'waiting': 'Need you!', 'done': 'All done!', 'hi': 'Hi!',
            'scroll': 'Scrolling', 'pets': 'Character', 'classic': 'Orange (original)', 'back': 'Back to Claude',
            'quit': 'Quit mascot', 'lang': 'Language', 'zh': 'Chinese', 'en': 'English',
            'claude-crab': 'Claude Crab', 'deepseek': 'DeepSeek-chan', 'shinchan': 'Shinchan', 'wangcai': 'Wangcai'}}
LANGS = ['zh', 'en']
KEY = '#ff00fe'                        # this colour is see-through
BODY, EDGE, BELLY, BLUSH, INK = '#E8875F', '#B95D3D', '#F6C3A8', '#F49BA0', '#3B2A26'
W, H = 220, 270

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except (AttributeError, OSError):
    pass


last = {'feed': 'all'}


def load():   # hooks rewrite the file on every tool call; if we catch it half-written, use the last good read
    try:
        new = json.load(open(STATE, encoding='utf8'))
        last.clear(); last.update(new)
    except (OSError, ValueError):
        pass
    return dict(last)


def save(**kw):
    s = load(); s.update(kw)
    json.dump(s, open(STATE, 'w', encoding='utf8'))


root = tk.Tk()
root.overrideredirect(True)
root.attributes('-topmost', True)
if MAC:   # macOS Tk has real per-pixel transparency instead of a key colour
    KEY = 'systemTransparent'
    root.attributes('-transparent', True)
    root.config(bg=KEY)
else:
    root.config(bg=KEY)
    root.attributes('-transparentcolor', KEY)
x0, y0 = load().get('pos', (root.winfo_screenwidth() - W - 40, root.winfo_screenheight() - H - 80))
root.geometry(f'{W}x{H}+{x0}+{y0}')
c = tk.Canvas(root, width=W, height=H, bg=KEY, highlightthickness=0)
c.pack()
FONT = 'PingFang SC' if MAC else 'Microsoft YaHei UI'
font_b = (FONT, 13 if MAC else 11, 'bold')
font_s = (FONT, 11 if MAC else 9, 'bold')


def bubble(text):
    while len(text.encode('gbk', 'ignore')) > 24:   # fit the window
        text = text[:-2] + '…'
    tw = len(text.encode('gbk', 'ignore')) * 8 + 24
    c.create_rectangle(110 - tw / 2, 10, 110 + tw / 2, 46, fill='white', outline=EDGE, width=2)
    c.create_polygon(102, 46, 118, 46, 110, 58, fill='white', outline=EDGE, width=2)
    c.create_line(103, 46, 117, 46, fill='white', width=3)
    c.create_text(110, 28, text=text, font=font_b, fill=INK)


def sprite_frames(pet, mood):
    if (pet, mood) not in frames:
        sheet = Image.open(os.path.join(HERE, 'pets', pet, PETS[pet]['spritesheetPath'])).convert('RGBA')
        row, out = ROWS[mood][0], []
        for col in range(8):
            im = sheet.crop((col * FW, row * FH, col * FW + FW, row * FH + FH)).resize((SW, SH), Image.LANCZOS)
            if not im.getchannel('A').getbbox():
                break
            if MAC:   # real alpha: keep the soft edges as they are
                out.append(ImageTk.PhotoImage(im)); continue
            # The window only has on/off transparency: drop faint pixels and blend soft edges onto dark ink, so
            # the outline doesn't pick up a pink fringe from the see-through colour.
            a = im.getchannel('A').point(lambda v: 255 if v >= 40 else 0)
            solid = Image.alpha_composite(Image.new('RGBA', im.size, INK + 'ff'), im).convert('RGB')
            bg = Image.new('RGB', im.size, KEY)
            bg.paste(solid, mask=a)
            out.append(ImageTk.PhotoImage(bg))
        frames[pet, mood] = out
    return frames[pet, mood]


def tr(key, default=None):   # default: for pets added later that have no translation yet
    return T.get(load().get('lang', 'zh'), T['zh']).get(key, default)


def draw():
    s, t = load(), time.time()
    feed, status = s.get('feed', 'all'), s.get('status', 'idle')
    if t - drag.get('at', 0) < 0.25:
        mood, text = drag['dir'], ''
    elif t - s.get('failed_at', 0) < 2.5:
        mood, text = 'failed', tr('failed')
    elif status == 'working':
        mood, text = s.get('mode', 'run'), s.get('task') or tr('scroll') + '.' * (int(t * 2) % 4)
    elif status == 'waiting':
        mood, text = 'waiting', tr('waiting')
    elif status == 'done' and t - s.get('done_at', 0) < 4:
        mood, text = 'done', tr('done')
    elif t < wave['until']:
        mood, text = 'wave', tr('hi') if wave['hello'] else ''
    else:
        mood, text = 'idle', ''
    c.delete('all')
    pet = s.get('pet', '')
    if pet in PETS:
        fs = sprite_frames(pet, mood)
        c.create_image(110, 238, image=fs[int(t * ROWS[mood][1]) % len(fs)], anchor='s')
    else:
        classic(CLASSIC.get(mood, 'sleep' if feed == 'off' and mood == 'idle' else 'idle'), t)
    if text:
        bubble(text)
    badge(feed)
    root.after(50, draw)


def classic(mood, t):   # the original drawn critter: idle, work, done, sleep
    bob = math.sin(t * (9 if mood == 'work' else 3)) * (2 if mood == 'work' else 3)
    if mood == 'done':
        bob = -abs(math.sin(t * 8)) * 10   # little hops
    y = 150 + bob
    # ears, body, belly
    for sx in (-1, 1):
        c.create_polygon(110 + sx * 22, y - 52, 110 + sx * 50, y - 78, 110 + sx * 56, y - 36,
                         fill=BODY, outline=EDGE, width=3, smooth=True)
    c.create_oval(48, y - 62, 172, y + 66, fill=BODY, outline=EDGE, width=3)
    c.create_oval(78, y + 2, 142, y + 58, fill=BELLY, outline='')
    for sx in (-1, 1):   # blush
        c.create_oval(110 + sx * 38 - 10, y - 4, 110 + sx * 38 + 10, y + 6, fill=BLUSH, outline='')
    # face
    blink = (t % 4) < 0.15
    if mood == 'sleep':
        for sx in (-1, 1):
            c.create_line(110 + sx * 20 - 8, y - 18, 110 + sx * 20 + 8, y - 18, fill=INK, width=3)
        c.create_text(160, y - 70 - (t * 8) % 12, text='z Z', font=font_b, fill=EDGE)
    elif mood == 'done':
        for sx in (-1, 1):
            c.create_line(110 + sx * 20 - 8, y - 14, 110 + sx * 20, y - 24, 110 + sx * 20 + 8, y - 14,
                          fill=INK, width=3, smooth=True)
        c.create_arc(98, y - 12, 122, y + 8, start=200, extent=140, style='arc', outline=INK, width=3)
    else:
        ey = y - 12 if mood == 'work' else y - 20   # looking down at the phone while Claude works
        for sx in (-1, 1):
            ex = 110 + sx * 20
            if blink and mood == 'idle':
                c.create_line(ex - 7, ey, ex + 7, ey, fill=INK, width=3)
            else:
                c.create_oval(ex - 7, ey - 9, ex + 7, ey + 9, fill=INK, outline='')
                c.create_oval(ex - 3, ey - 6, ex + 2, ey - 1, fill='white', outline='')
        c.create_arc(102, y - 6, 118, y + 6, start=200, extent=140, style='arc', outline=INK, width=2)
    if mood == 'work':   # a tiny phone and two paws; the screen flickers like a scrolling feed
        c.create_rectangle(94, y + 14, 126, y + 60, fill='#222', outline=INK, width=2)
        k = int(t * 3) % 3
        c.create_rectangle(98, y + 18, 122, y + 56, fill=['#ff4f7b', '#7b5cff', '#29c4ff'][k], outline='')
        for sx in (-1, 1):
            c.create_oval(110 + sx * 18 - 8, y + 36, 110 + sx * 18 + 8, y + 50, fill=BODY, outline=EDGE, width=2)


def badge(feed):   # what you'll scroll
    label = tr('badge_off') if feed == 'off' else tr(feed)
    bw = len(label.encode('gbk', 'ignore')) * 7 + 20
    c.create_rectangle(110 - bw / 2, 242, 110 + bw / 2, 264, fill=INK, outline='')
    c.create_text(110, 253, text=label, font=font_s, fill='white')


def pick_feed(k):
    save(feed=k)
    if k == 'off':   # "不刷": close whatever feed is open right now
        threading.Thread(target=stop_feeds, daemon=True).start()


MFONT = (FONT, 13 if MAC else 11)
menu, pets, langs = (tk.Menu(root, tearoff=0, font=MFONT) for _ in range(3))
choice, pet_choice, lang_choice = tk.StringVar(), tk.StringVar(), tk.StringVar()


def build_menu():   # (re)built each time it opens, in the current language
    s = load()
    choice.set(s.get('feed', 'all')); pet_choice.set(s.get('pet', '')); lang_choice.set(s.get('lang', 'zh'))
    for m in (menu, pets, langs):
        m.delete(0, 'end')
    for key in FEEDS:
        menu.add_radiobutton(label=tr(key), variable=choice, value=key, command=lambda k=key: pick_feed(k))
    menu.add_separator()
    for key, name in [('', tr('classic'))] + [(k, tr(k, p.get('displayName', k))) for k, p in PETS.items()]:
        pets.add_radiobutton(label=name, variable=pet_choice, value=key, command=lambda k=key: save(pet=k))
    menu.add_cascade(label=tr('pets'), menu=pets)
    for key in LANGS:
        langs.add_radiobutton(label=tr(key), variable=lang_choice, value=key, command=lambda k=key: save(lang=k))
    menu.add_cascade(label=tr('lang'), menu=langs)
    menu.add_separator()
    menu.add_command(label=tr('back'), command=lambda: bring_back(load().get('back')))
    menu.add_command(label=tr('quit'), command=root.destroy)


def popup(e):
    build_menu()
    menu.tk_popup(e.x_root, e.y_root)


drag = {}
wave = {'until': time.time() + 2, 'hello': True}   # waves hello on start, and when the mouse comes by


def press(e):
    drag.update(x=e.x_root, y=e.y_root, wx=root.winfo_x(), wy=root.winfo_y(), moved=False, last=e.x_root)


def motion(e):
    dx, dy = e.x_root - drag['x'], e.y_root - drag['y']
    if abs(dx) + abs(dy) > 4:
        drag['moved'] = True
    if e.x_root != drag.get('last', e.x_root):   # run the way it's dragged
        drag.update(dir='right' if e.x_root > drag['last'] else 'left', at=time.time())
    drag['last'] = e.x_root
    root.geometry(f'+{drag["wx"] + dx}+{drag["wy"] + dy}')


def release(e):
    if drag.get('moved'):
        save(pos=(root.winfo_x(), root.winfo_y()))
    else:
        popup(e)


c.bind('<ButtonPress-1>', press)
c.bind('<B1-Motion>', motion)
c.bind('<ButtonRelease-1>', release)
c.bind('<ButtonRelease-3>', popup)
c.bind('<ButtonRelease-2>', popup)   # right click on macOS
c.bind('<Enter>', lambda e: wave.update(until=time.time() + 1.5, hello=False))
open(MASCOT_PID, 'w').write(str(os.getpid()))
draw()
root.mainloop()
