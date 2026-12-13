# Installs the doomscroll mascot (Windows; macOS beta) into Claude Code, and into Codex / Gemini CLI if found.
#   python install.py            install (or reinstall)
#   python install.py uninstall  remove the hooks and the /pet command
#   python install.py import X   add a pet: X = a Petdex / Codex pet .zip, a pet folder, or "codex"
#                                (copies every pet in ~/.codex/pets, e.g. ones installed with npx petdex)
# Keep this folder where it is after installing: the hooks point at it.
import json, os, re, shutil, subprocess, sys, tempfile, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')
HOME = os.path.expanduser('~')
CLAUDE = os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(HOME, '.claude')
PET_CMD = os.path.join(CLAUDE, 'commands', 'pet.md')
PY = sys.executable.replace('\\', '/')
SCRIPT = f'{HERE}/doomscroll.py'
# Each agent: config folder, hooks file, event -> doomscroll command, timeout (and its unit).
AGENTS = {
    'Claude Code': (CLAUDE, 'settings.json', {'SessionStart': 'pet-start', 'UserPromptSubmit': 'open', 'Stop': 'close',
                    'PreToolUse': 'tool', 'PostToolUseFailure': 'fail', 'Notification': 'notify'}, 15),
    'Codex': (os.environ.get('CODEX_HOME') or os.path.join(HOME, '.codex'), 'hooks.json',
              {'SessionStart': 'pet-start', 'UserPromptSubmit': 'open', 'Stop': 'close', 'PreToolUse': 'tool',
               'PermissionRequest': 'notify'}, 15),
    'Gemini CLI': (os.path.join(HOME, '.gemini'), 'settings.json',
                   {'SessionStart': 'pet-start', 'BeforeAgent': 'open', 'AfterAgent': 'close', 'BeforeTool': 'tool',
                    'Notification': 'notify'}, 15000),   # milliseconds
}

def load(path):
    if not os.path.isfile(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return json.load(f)

def save(path, cfg):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.isfile(path):
        shutil.copy(path, path + time.strftime('.bak-%Y%m%d-%H%M%S'))
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def strip(cfg):   # drop any earlier doomscroll hook commands, keep every other hook
    hooks = cfg.get('hooks', {})
    for ev in list(hooks):
        for e in hooks[ev]:
            e['hooks'] = [h for h in e.get('hooks', []) if 'doomscroll.py' not in h.get('command', '')]
        hooks[ev] = [e for e in hooks[ev] if e['hooks']]
        if not hooks[ev]:
            del hooks[ev]
    return cfg

def found_agents():   # agents whose config folder exists (Claude Code always)
    return {k: v for k, v in AGENTS.items() if k == 'Claude Code' or os.path.isdir(v[0])}

def install():
    if os.name != 'nt' and sys.platform != 'darwin':
        sys.exit('Windows or macOS only.')
    try:
        import PIL  # noqa: F401
    except ImportError:
        print('Installing Pillow...')
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--user', 'pillow'])
    for name, (folder, fname, events, timeout) in found_agents().items():
        path = os.path.join(folder, fname)
        cfg = strip(load(path))
        hooks = cfg.setdefault('hooks', {})
        for ev, arg in events.items():
            hooks.setdefault(ev, []).append(
                {'hooks': [{'type': 'command', 'command': f'"{PY}" "{SCRIPT}" {arg}', 'timeout': timeout}]})
        if name == 'Gemini CLI':
            cfg.setdefault('hooksConfig', {})['enabled'] = True
        save(path, cfg)
        print(f'  {name}: hooks added to {path}')
    os.makedirs(os.path.dirname(PET_CMD), exist_ok=True)
    with open(PET_CMD, 'w', encoding='utf-8') as f:
        f.write('---\ndescription: Show/hide the doomscroll mascot\n'
                f'allowed-tools: Bash("{PY}" "{SCRIPT}" pet)\n---\n'
                f'!`"{PY}" "{SCRIPT}" pet`\n\nThe mascot has been toggled. Reply only "OK".\n')
    print('Installed. Restart your agent; the mascot appears when a session starts (/pet in Claude Code).')
    if 'Codex' in found_agents():
        print('Codex: open Codex, run /hooks once and trust the new hooks (Codex skips untrusted hooks).')

def uninstall():
    for name, (folder, fname, _, _) in found_agents().items():
        path = os.path.join(folder, fname)
        if os.path.isfile(path) and 'doomscroll.py' in open(path, encoding='utf-8').read():
            save(path, strip(load(path)))
            print(f'  {name}: hooks removed')
    if os.path.isfile(PET_CMD) and 'doomscroll.py' in open(PET_CMD, encoding='utf-8').read():
        os.remove(PET_CMD)
    if os.path.isfile(SCRIPT):
        subprocess.run([sys.executable, SCRIPT, "close"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    print('Removed the hooks and /pet. You can delete this folder now.')

def find_pets(root):   # every folder under root that holds a pet.json
    for d, _, files in os.walk(root):
        if 'pet.json' in files:
            yield d

def add_pet(src, fallback):
    with open(os.path.join(src, 'pet.json'), encoding='utf-8') as f:
        meta = json.load(f)
    sheet = meta.get('spritesheetPath') or next((n for n in ('spritesheet.webp', 'spritesheet.png')
                                                 if os.path.isfile(os.path.join(src, n))), None)
    if not sheet or not os.path.isfile(os.path.join(src, sheet)):
        print(f'  skipped {src}: no spritesheet'); return
    meta['spritesheetPath'] = sheet
    slug = re.sub(r'[^\w.-]+', '-', str(meta.get('id') or fallback)).strip('-') or 'pet'
    dst = os.path.join(HERE, 'pets', slug)
    shutil.rmtree(dst, ignore_errors=True); os.makedirs(dst)
    shutil.copy(os.path.join(src, sheet), dst)
    with open(os.path.join(dst, 'pet.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f'  added {meta.get("displayName", slug)} -> pets/{slug}')

def import_pets(arg):
    if arg == 'codex':
        arg = os.path.join(os.path.expanduser('~'), '.codex', 'pets')
    if not os.path.exists(arg):
        sys.exit(f'Not found: {arg}')
    name = os.path.splitext(os.path.basename(arg.rstrip('/\\')))[0]
    with tempfile.TemporaryDirectory() as tmp:
        root = arg
        if zipfile.is_zipfile(arg):
            zipfile.ZipFile(arg).extractall(tmp); root = tmp
        found = list(find_pets(root))
        if not found:
            sys.exit('No pet.json found in it.')
        for d in found:
            add_pet(d, name if d == root else os.path.basename(d))
    print('Restart the mascot (/pet twice) and pick it from the Character menu.')

if __name__ == '__main__':
    a = sys.argv[1:]
    if a[:1] == ['import'] and len(a) == 2: import_pets(a[1])
    elif a == ['uninstall']: uninstall()
    else: install()
