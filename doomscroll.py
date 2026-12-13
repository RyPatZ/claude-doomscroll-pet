# Doomscroll mode for Claude Code: while Claude works, the feed you picked on the mascot plays; when Claude
# finishes, the feed closes and the window you sent the prompt from comes back to the front.
# It also feeds the mascot what Claude is doing, Codex-pet style. Hooked up globally in ~/.claude/settings.json:
# UserPromptSubmit -> open, Stop -> close, PreToolUse -> tool, PostToolUseFailure -> fail, Notification -> notify,
# SessionStart -> pet-start. "pet" shows/hides the mascot (the /pet command).
# Usage: python doomscroll.py open|close|tool|fail|notify|pet|pet-start
import ctypes, json, os, signal, subprocess, sys, time

MAC = sys.platform == 'darwin'   # macOS support is a separate code path; Windows behaviour is unchanged
if not MAC:
    import ctypes.wintypes as wt

if MAC:
    CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
else:
    CHROME = next((c for c in (os.path.join(os.environ.get(v, ''), r'Google\Chrome\Application\chrome.exe')
                               for v in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA')) if os.path.isfile(c)),
                  r'C:\Program Files\Google\Chrome\Application\chrome.exe')   # first Chrome install found
SITES = {   # name: (url, page language)
    'douyin': ('https://www.douyin.com/?recommend=1&from_nav=1', 'zh-CN,zh'),
    'tiktok': ('https://www.tiktok.com/foryou', 'en-US,en'),
    'reels': ('https://www.instagram.com/reels/', 'en-US,en'),
    'shorts': ('https://www.youtube.com/shorts', 'en-US,en'),
}
ALL = ['douyin', 'tiktok', 'reels']   # "all": three windows side by side


def mac_screen():   # main screen size in points, from the desktop's bounds (no permission needed)
    try:
        out = subprocess.run(['osascript', '-e', 'tell application "Finder" to get bounds of window of desktop'],
                             capture_output=True, text=True, timeout=5).stdout
        x0, y0, x1, y1 = (int(v) for v in out.split(','))
        return x1 - x0, y1 - y0
    except (OSError, ValueError, subprocess.SubprocessError):
        return 1440, 900


if MAC:
    SCREEN_W, SCREEN_H = mac_screen()
    SCREEN_H -= 25   # menu bar
else:
    SCREEN_W, SCREEN_H = ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)  # main screen
HERE = os.path.dirname(os.path.abspath(__file__))
PROFILES = os.path.join(HERE, 'profiles')
PIDS = os.path.join(PROFILES, 'pids.txt')   # main Chrome process of each open feed window
STATE = os.path.join(HERE, 'state.json')    # shared with mascot.py: feed choice, status, window to return to
MASCOT_PID = os.path.join(HERE, 'mascot.pid')
# What the mascot says while Claude works: verb per tool. Reading tools play the "review" row, the rest "running".
VERB = {'zh': {'Read': '看', 'Grep': '搜', 'Glob': '找', 'WebSearch': '搜', 'WebFetch': '读', 'Edit': '改', 'Write': '写',
               'NotebookEdit': '改', 'Bash': '跑', 'PowerShell': '跑', 'Agent': '派活', 'Skill': '用'},
        'en': {'Read': 'Reading', 'Grep': 'Searching', 'Glob': 'Finding', 'WebSearch': 'Searching', 'WebFetch': 'Reading',
               'Edit': 'Editing', 'Write': 'Writing', 'NotebookEdit': 'Editing', 'Bash': 'Running',
               'PowerShell': 'Running', 'Agent': 'Delegating', 'Skill': 'Using'}}   # per mascot language
# Other agents' tool names -> the Claude tool with the same job (Codex: apply_patch; Gemini CLI: snake_case tools)
ALIAS = {'apply_patch': 'Edit', 'shell': 'Bash', 'local_shell': 'Bash', 'exec_command': 'Bash',
         'read_file': 'Read', 'read_many_files': 'Read', 'list_directory': 'Glob', 'glob': 'Glob',
         'search_file_content': 'Grep', 'grep': 'Grep', 'write_file': 'Write', 'replace': 'Edit',
         'run_shell_command': 'Bash', 'web_fetch': 'WebFetch', 'google_web_search': 'WebSearch'}
REVIEW = {'Read', 'Grep', 'Glob', 'WebSearch', 'WebFetch'}
INFO = {}   # the hook's stdin JSON
u = None if MAC else ctypes.windll.user32


def load():
    try:
        return json.load(open(STATE, encoding='utf8'))
    except (OSError, ValueError):
        return {'feed': 'all'}


def save(**kw):
    s = load(); s.update(kw)
    json.dump(s, open(STATE, 'w', encoding='utf8'))


def alive(pid):
    if MAC:
        try:
            os.kill(pid, 0); return True
        except OSError:
            return False
    out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/FO', 'CSV', '/NH'], capture_output=True, text=True)
    return f'"{pid}"' in out.stdout


def running():
    if not os.path.exists(PIDS):
        return []
    pids = [int(p) for p in open(PIDS).read().split()]
    if MAC:
        return [p for p in pids if alive(p)]
    alive = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True).stdout
    return [p for p in pids if f'"{p}"' in alive]


def set_prefs(profile, langs):   # page language, and no "Translate this page?" bubble on camera
    path = os.path.join(profile, 'Default', 'Preferences')
    prefs = json.load(open(path, encoding='utf8')) if os.path.exists(path) else {}
    prefs.setdefault('intl', {}).update(accept_languages=langs, selected_languages=langs)
    prefs.setdefault('translate', {})['enabled'] = False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(prefs, open(path, 'w', encoding='utf8'))


def spawn(args, **kw):
    if MAC:
        return subprocess.Popen(args, start_new_session=True, **kw)
    # The VS Code extension kills a hook's child processes when the hook ends (the CLI doesn't), so break away from
    # its job; if the job doesn't allow that, fall back to a plain detached start.
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        return subprocess.Popen(args, creationflags=flags | 0x01000000, **kw)   # CREATE_BREAKAWAY_FROM_JOB
    except OSError:
        return subprocess.Popen(args, creationflags=flags, **kw)


def open_feeds():
    s, prompt = load(), INFO.get('prompt', '').strip()
    # you just hit Enter there, so that's where to return
    save(status='working', mode='run', task=prompt.splitlines()[0] if prompt else '', back=front_window())
    if s.get('feed') == 'off' or running() or prompt.startswith('/pet'):
        return
    names = ALL if s.get('feed', 'all') == 'all' else [s['feed']]
    if len(names) == 1:   # one big phone-shaped window in the middle
        h = SCREEN_H; w = h * 9 // 16; boxes = [((SCREEN_W - w) // 2, 0, w, h)]
    else:
        w = SCREEN_W // len(names); boxes = [(i * w, 0, w, SCREEN_H) for i in range(len(names))]
    pids = []
    for name, (x, y, w, h) in zip(names, boxes):
        url, langs = SITES[name]
        profile = os.path.join(PROFILES, f'doomscroll-{name}')
        set_prefs(profile, langs)
        pids.append(spawn(
            [CHROME, f'--user-data-dir={profile}', f'--app={url}', f'--window-position={x},{y}', f'--window-size={w},{h}',
             '--autoplay-policy=no-user-gesture-required', '--no-first-run', '--no-default-browser-check',
             '--hide-crash-restore-bubble', f'--lang={langs.split(",")[0]}'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid)
    open(PIDS, 'w').write(' '.join(map(str, pids)))
    if MAC:   # new Chrome windows come to the front on their own
        return
    # Windows won't let a background process pull windows to the front, so a detached helper pins them on top
    # once they appear; the hook itself returns straight away.
    spawn([sys.executable, os.path.abspath(__file__), 'raise'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def raise_feeds():   # pin each feed window always-on-top; gives up after 15 s
    pids, done = set(running()), set()
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def each(hwnd, _):
        pid = wt.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd):
            u.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)   # HWND_TOPMOST, keep size/pos, show
            done.add(pid.value)
        return True
    for _ in range(60):
        u.EnumWindows(proc(each), 0)
        if done >= pids:
            break
        time.sleep(0.25)
    with open(os.path.join(HERE, 'feed.log'), 'a') as f:   # to check the windows survived the hook
        f.write(f"{time.strftime('%m-%d %H:%M:%S')} launched {len(pids)}, pinned {len(done)}, alive {len(running())}\n")


def front_window():   # Windows: the foreground window handle; macOS: the frontmost app's bundle id
    if not MAC:
        return u.GetForegroundWindow()
    try:
        asn = subprocess.run(['lsappinfo', 'front'], capture_output=True, text=True, timeout=3).stdout.strip()
        out = subprocess.run(['lsappinfo', 'info', '-only', 'bundleid', asn], capture_output=True, text=True,
                             timeout=3).stdout
        return out.split('=', 1)[1].strip().strip('"') if '=' in out else None
    except (OSError, subprocess.SubprocessError):
        return None


def bring_back(hwnd):   # put the window you prompted from in front again
    if MAC:
        if isinstance(hwnd, str) and hwnd and hwnd != '[ NULL ]':
            subprocess.run(['open', '-b', hwnd], capture_output=True)
        return
    if not hwnd or not isinstance(hwnd, int) or not u.IsWindow(hwnd):
        return
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)   # SW_RESTORE
    u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)   # a tap of Alt lets this process take the focus
    u.SetForegroundWindow(hwnd)


def close_windows(pids):   # what clicking X does: WM_CLOSE to each visible window (taskkill without /F doesn't always)
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def each(hwnd, _):
        pid = wt.DWORD(); u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd):
            u.PostMessageW(hwnd, 0x0010, 0, 0)
        return True
    u.EnumWindows(proc(each), 0)


def close_feeds(status='done'):
    save(status=status, done_at=time.time())
    if stop_feeds():
        bring_back(load().get('back'))


def stop_feeds():   # close any open feed windows; True if there were some
    pids = running()
    if not pids:
        return False
    if MAC:   # SIGTERM = a normal quit, so Chrome saves its cookies; SIGKILL whatever is left after 3 s
        for p in pids:
            try:
                os.kill(p, signal.SIGTERM)
            except OSError:
                pass
        end = time.time() + 3
        while time.time() < end and any(alive(p) for p in pids):
            time.sleep(0.1)
        for p in pids:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        return True
    # Ask the windows to close first, so Chrome saves its cookies (a hard kill right after logging in loses the
    # login); force-kill (/T: with child processes) whatever is still there after 3 s.
    pid_args = [a for p in pids for a in ('/PID', str(p))]
    k = ctypes.windll.kernel32
    handles = [h for h in (k.OpenProcess(0x00100000, False, p) for p in pids) if h]   # SYNCHRONIZE
    close_windows(set(pids))
    arr = (wt.HANDLE * len(handles))(*handles)
    if handles and k.WaitForMultipleObjects(len(handles), arr, True, 3000) == 0x102:   # WAIT_TIMEOUT
        subprocess.run(['taskkill', '/F', '/T'] + pid_args, capture_output=True)
    for h in handles:
        k.CloseHandle(h)
    return True


def tool():   # PreToolUse: tell the mascot what Claude is doing right now
    name, args = INFO.get('tool_name', ''), INFO.get('tool_input') or {}
    name = ALIAS.get(name, name)
    if not isinstance(args, dict):
        args = {}
    path = args.get('file_path') or args.get('notebook_path') or args.get('absolute_path') or args.get('path') or ''
    cmd = args.get('command')
    cmd = ' '.join(cmd) if isinstance(cmd, list) else (cmd or '')
    detail = (os.path.basename(str(path)) or args.get('description') or args.get('pattern') or args.get('query')
              or args.get('url') or args.get('skill') or cmd.split('\n')[0][:30] or '')
    verbs = VERB.get(load().get('lang', 'zh'), VERB['zh'])
    save(status='working', mode='review' if name in REVIEW else 'run', task=f"{verbs.get(name, name)} {detail}".strip())


def fail():   # PostToolUseFailure: a short sad moment
    save(failed_at=time.time())


def notify():   # Notification: Claude needs you (a permission prompt, or waiting for input). Feed away, window back.
    if load().get('status') == 'working':
        close_feeds('waiting')


def mascot_pid():
    try:
        pid = int(open(MASCOT_PID).read())
    except (OSError, ValueError):
        return None
    return pid if alive(pid) else None


def pet(toggle=True):   # show the mascot; with toggle, hide it if it's already up
    pid = mascot_pid()
    if pid and toggle:
        if MAC:
            os.kill(pid, signal.SIGTERM)
        else:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
    elif not pid:
        exe = sys.executable if MAC else sys.executable.replace('python.exe', 'pythonw.exe')
        spawn([exe, os.path.join(HERE, 'mascot.py')], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def background_session():   # claude-mem's observer runs its own Claude sessions; their hooks must not touch the feed
    where = (INFO.get('cwd', '') + ' ' + INFO.get('transcript_path', '')).replace('\\', '/').lower()
    return 'claude-mem' in where


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd not in ('raise', 'pet') and sys.stdin and not sys.stdin.isatty():
        try:
            INFO.update(json.loads(sys.stdin.buffer.read().decode('utf8') or '{}'))
        except ValueError:
            pass
    if background_session():
        sys.exit(0)
    {'open': open_feeds, 'close': close_feeds, 'raise': raise_feeds, 'tool': tool, 'fail': fail, 'notify': notify,
     'pet': pet, 'pet-start': lambda: pet(toggle=False)}[cmd]()
    if cmd == 'close':   # Codex wants JSON on stdout from a Stop hook; an empty object means "carry on" everywhere
        print('{}')
