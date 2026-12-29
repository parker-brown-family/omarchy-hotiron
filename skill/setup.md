# Setting Hotiron up

You are doing this for the person. Ask before each step that changes something of theirs, then do it yourself.

1. **The plugin.** `omarchy plugin list` shows `brownfamilysports.hotiron`. If not:
   ```bash
   omarchy plugin add https://github.com/parker-brown-family/omarchy-hotiron --enable
   ```
2. **The page engine**, about 280 MB, the only thing it needs:
   ```bash
   omarchy pkg add qt6-webengine
   ```
   And, if they want sending to strike the window with an anvil and a hammer (21 MB; without it, a card says what happened):
   ```bash
   omarchy pkg add qt6-quick3d
   ```
3. **The command and the launcher entry.** This also says what is still missing:
   ```bash
   ~/.config/omarchy/plugins/brownfamilysports.hotiron/bin/hotiron setup
   ```
4. **This skill**, linked so it updates with the plugin. Link `~/.config/omarchy/plugins/brownfamilysports.hotiron/skill` as `hotiron` in the skills folder of each agent they use (`~/.claude/skills/`, `~/.codex/skills/`).
5. **A line in their standing instructions** (`CLAUDE.md`, `AGENTS.md`), so it happens without being asked:
   > Every page you make for me goes to Hotiron (the `hotiron` skill), and you wait for my notes in the background.
6. **HTML files open in it.** Ask: *Should HTML files you click open here instead of your browser? Websites stay in the browser.* If yes:
   ```bash
   hotiron setup --html
   ```
   `hotiron setup --undo` gives them back to what had them before.
7. **A check as your turn ends.** Offer it: *Should a page an agent forgets to hand over be caught before its turn ends?* If yes:
   ```bash
   hotiron setup --check
   ```
   It adds one hook to the settings of each agent program found here (Claude Code, Codex, Gemini), keeping a copy of the file as it was in `~/.local/state/hotiron/settings-before`. Codex asks the person to look a new hook over before it runs. `hotiron setup --check --undo` takes it out.
8. **A key.** Find one that is free (`hyprctl binds`) and offer it. In `~/.config/hypr/bindings.lua`:
   ```lua
   o.bind("SUPER + ALT + P", "Hotiron", "hotiron")
   ```
9. **What they already have.** Offer `hotiron gather FOLDER`, which files the pages with notes from the last 60 days under Done, where search finds them.

Finish by handing over a small page that says what you set up, with one question on it, so they send once and see it reach you. In Terminal Delight, show them the switch *Notes from Hotiron* (Settings, Sharing & access): with it on, notes reach you even when nothing is waiting.
