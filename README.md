# Claude Code 刷视频吉祥物

你给 Claude 发完消息，它干活的时候，屏幕中间自动弹出抖音（也可以选 TikTok / Reels）给你刷。Claude 一干完，视频窗口自动关掉，切回你原来的窗口。

桌面上还有一个小吉祥物，会实时冒气泡，告诉你 Claude 在干什么（在看哪个文件、在跑什么命令），需要你确认的时候会喊「等你确认！」。

## 需要什么

- **Windows 10 或 11**（Mac 用不了）
- **Claude Code**（终端版和 VS Code 插件版都可以）
- **Python 3.8 或更新的版本**：在 python.org 下载。安装时记得勾选「Add Python to PATH」
- **Google Chrome**

## 安装（3 步）

1. 在本页点绿色的 **Code → Download ZIP** 下载（或 `git clone`），解压到一个**以后不会动的位置**，比如 `D:\tools\claude-doomscroll-pet`。装好之后不要移动或删除这个文件夹，Claude 每次都是从这里调用它的。
2. 在这个文件夹里打开终端，运行：
   ```
   python install.py
   ```
   它会自动做三件事：装好需要的 Pillow 库；把 hook 加进 `~/.claude/settings.json`（原来的设置会先备份成 `settings.json.bak-日期`，你原有的 hook 一个都不会动）；加一个 `/pet` 命令。
3. 重启 Claude Code，吉祥物就会出现在桌面上。

## 怎么用

- **点吉祥物**会弹出菜单：
  - 选刷什么：抖音 / TikTok / Reels / 三个一起 / 不刷
  - 换角色
  - 切换中英文
  - 回到 Claude 窗口
- **拖动**吉祥物可以换它的位置。
- 想换别的角色：把 Codex 宠物格式的角色（一个文件夹，里面是 `pet.json` 和 `spritesheet.webp`，8×9 帧，每帧 192×208）放进 `pets/`，重启吉祥物，就能在「换角色」里选到。
- 在 Claude 里输入 `/pet` 可以收起或显示吉祥物。
- **第一次用每个平台时要登录一次。**先在吉祥物菜单里选好平台，然后发一句话给 Claude，等视频窗口弹出来，在里面扫码或输入账号登录。之后会一直保持登录。这些登录信息只保存在你这个文件夹的 `profiles` 里。

## 小提示

- 视频窗口会挡住屏幕。Claude 需要你确认权限时，窗口会自动收起，吉祥物也会提醒你。
- 如果你按 Esc 打断了 Claude，视频窗口可能会留在屏幕上不关。这时在文件夹里运行 `python doomscroll.py close` 就能关掉。
- 想换回正常工作模式，在菜单里选「不刷」就行。

## 卸载

```
python install.py uninstall
```
这条命令会删掉加进去的 hook 和 `/pet` 命令，之后整个文件夹可以直接删除。

---

## English

A desktop mascot for **Claude Code on Windows**. When you send Claude a prompt, a Douyin / TikTok / Reels feed pops up so you can scroll while it works. When Claude finishes, the feed closes and your window comes back. The mascot's speech bubble shows what Claude is doing right now, and it tells you when Claude needs your approval.

**Requirements:** Windows 10/11, Claude Code, Python 3.8+ (on PATH), Google Chrome.

**Install:** download this repo, put it somewhere permanent, run `python install.py`, then restart Claude Code. It merges hooks into `~/.claude/settings.json`; your existing settings are backed up and left alone. It also adds a `/pet` command.

**Uninstall:** `python install.py uninstall`.

Works with Claude Code only: it is driven by Claude Code hooks.
