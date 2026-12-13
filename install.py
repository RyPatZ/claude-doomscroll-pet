# Installs the doomscroll mascot for Claude Code (Windows).
#   python install.py            install (or reinstall)
#   python install.py uninstall  remove the hooks and the /pet command
#   python install.py import X   add a pet: X = a Petdex / Codex pet .zip, a pet folder, or "codex"
#                                (copies every pet in ~/.codex/pets, e.g. ones installed with npx petdex)
# Keep this folder where it is after installing: the hooks point at it.
import json, os, re, shutil, subprocess, sys, tempfile, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')
CLAUDE = os.path.join(os.path.expanduser('~'), '.claude')
SETTINGS = os.path.join(CLAUDE, 'settings.json')
PET_CMD = os.path.join(CLAUDE, 'commands', 'pet.md')
PY = sys.executable.replace('\\', '/')
SCRIPT = f'{HERE}/doomscroll.py'
HOOKS = {'SessionStart': 'pet-start', 'UserPromptSubmit': 'open', 'Stop': 'close', 'PreToolUse': 'tool',
         'PostToolUseFailure': 'fail', 'Notification': 'notify'}

def load():
    if not os.path.isfile(SETTINGS):
        return {}
    with open(SETTINGS, encoding='utf-8') as f:
        return json.load(f)

def save(cfg):
    os.makedirs(CLAUDE, exist_ok=True)
    if os.path.isfile(SETTINGS):
        shutil.copy(SETTINGS, SETTINGS + time.strftime('.bak-%Y%m%d-%H%M%S'))
    with open(SETTINGS, 'w', encoding='utf-8') as f:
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

def install():
    if os.name != 'nt':
        sys.exit('Windows only.')
    try:
        import PIL  # noqa: F401
    except ImportError:
        print('Installing Pillow...')
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--user', 'pillow'])
    cfg = strip(load())
    hooks = cfg.setdefault('hooks', {})
    for ev, arg in HOOKS.items():
        hooks.setdefault(ev, []).append({'hooks': [{'type': 'command', 'command': f'"{PY}" "{SCRIPT}" {arg}', 'timeout': 15}]})
    save(cfg)
    os.makedirs(os.path.dirname(PET_CMD), exist_ok=True)
    with open(PET_CMD, 'w', encoding='utf-8') as f:
        f.write('---\ndescription: Show/hide the doomscroll mascot\n'
                f'allowed-tools: Bash("{PY}" "{SCRIPT}" pet)\n---\n'
                f'!`"{PY}" "{SCRIPT}" pet`\n\nThe mascot has been toggled. Reply only "OK".\n')
    print('Installed. Restart Claude Code; the mascot appears when a session starts (or type /pet).')

def uninstall():
    save(strip(load()))
    if os.path.isfile(PET_CMD) and 'doomscroll.py' in open(PET_CMD, encoding='utf-8').read():
        os.remove(PET_CMD)
    subprocess.run([sys.executable, SCRIPT, "close"]) if os.path.isfile(SCRIPT) else None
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
