# Claude Code Doomscroll Mascot

**English** | [中文](README.zh-CN.md)

When you send Claude a prompt, a Douyin feed pops up in the middle of your screen while it works. You can pick TikTok or Instagram Reels instead. When Claude is done, the feed closes and you're back in the window you were using.

A small mascot sits on your desktop. Its speech bubble shows what Claude is doing right now, such as which file it's reading or which command it's running. When Claude needs you to approve something, it shouts "等你确认！" ("Waiting for you!").

## Requirements

- **Windows 10 or 11**, or **macOS** (beta: not tested on a Mac yet, so please report problems in an issue).
- **One of these coding agents:**
  - **Claude Code** (terminal or VS Code extension): full support.
  - **Codex** (beta): works the same, except it has no "tool failed" moment.
  - **Gemini CLI** (beta).
- **Python 3.8 or newer**, from python.org. On Windows, tick "Add Python to PATH" when you install it. On a Mac, use the python.org installer: it includes the Tk the mascot needs.
- **Google Chrome.**

Chat websites such as chatgpt.com and claude.ai can't trigger it. The mascot is driven by the agent's hooks.

## Install (3 steps)

1. On this page, click the green **Code → Download ZIP**, or `git clone` the repo. Unzip it somewhere you won't move it later, for example `D:\tools\claude-doomscroll-pet`. Don't move or delete the folder after installing: Claude runs the tool from there every time.
2. Open a terminal in that folder and run:
   ```
   python install.py
   ```
   On a Mac, use `python3 install.py`. This does three things:
   - installs the Pillow library the mascot needs
   - adds the hooks to every agent it finds: `~/.claude/settings.json` for Claude Code, `~/.codex/hooks.json` for Codex, `~/.gemini/settings.json` for Gemini CLI. Each file is backed up to `<name>.bak-<date>` first, and none of your existing hooks are changed.
   - adds a `/pet` command to Claude Code
3. Restart your agent. The mascot appears on your desktop.
   - **Codex only:** Codex won't run new hooks until you trust them. Open Codex, type `/hooks` and trust the doomscroll hooks.

## Use

- **Click** the mascot to open its menu:
  - what to scroll: Douyin, TikTok, Reels, all three, or nothing
  - change character
  - switch language (Chinese / English)
  - jump back to the Claude window
- **Drag** the mascot to move it.
- Type `/pet` in Claude to hide or show the mascot.
- **Log in once per site.** Pick the site in the mascot menu, send Claude a message, and log in (scan the QR code or enter your account) in the window that opens. You stay logged in after that. Logins are kept only in this folder, under `profiles`.
- Four characters come built in: Wangcai, Claude Crab, DeepSeek-chan and Shinchan. To get more, see "Import characters from Petdex" below.

## Import characters from Petdex

[Petdex](https://petdex.dev/) has thousands of Codex desktop pets, and all of them work here. The four built-in characters come from there too.

1. Download a character you like from Petdex. You'll get a zip. Characters you've installed into Codex with `npx petdex install <name>` work too; see step 3.
2. In this folder, run this, with the path to your zip:
   ```
   python install.py import C:\Users\you\Downloads\boba.zip
   ```
   The files can sit at the top of the zip or inside a folder in it. Both `spritesheet.webp` and `.png` work.
3. To bring in every character you installed into Codex with `npx petdex install`, run this. It imports everything in `~/.codex/pets`:
   ```
   python install.py import codex
   ```
4. Type `/pet` twice in Claude to restart the mascot. Then click it and open **Character** to pick the new one.

## Tips

- The feed window covers part of the screen. When Claude needs you to approve something, the feed closes on its own and the mascot tells you.
- If you stop Claude with Esc, the feed may stay open. Run `python doomscroll.py close` in this folder to close it.
- To get back to normal work, pick "nothing" (不刷) in the menu.

## Credits

All characters come from [Petdex](https://petdex.dev/): open-source Codex desktop pets submitted by its community. Each one belongs to its creator. Petdex says these are user-submitted fan art and that it claims no rights to any underlying IP. If you made one of them and don't want it here, open an issue and I'll remove it.

## Uninstall

```
python install.py uninstall
```
This removes the hooks and the `/pet` command. After that you can delete the folder.
