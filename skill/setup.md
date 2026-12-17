# Setting Artifactory up

You are doing this for the person. Ask before each step that changes something of theirs, then do it yourself.

1. **The plugin.** `omarchy plugin list` shows `brownfamilysports.artifactory`. If not:
   ```bash
   omarchy plugin add https://github.com/parker-brown-family/omarchy-artifactory --enable
   ```
2. **The page engine**, about 280 MB, the only thing it needs:
   ```bash
   omarchy pkg add qt6-webengine
   ```
3. **The command and the launcher entry.** This also says what is still missing:
   ```bash
   ~/.config/omarchy/plugins/brownfamilysports.artifactory/bin/artifactory setup
   ```
4. **This skill**, linked so it updates with the plugin. Link `~/.config/omarchy/plugins/brownfamilysports.artifactory/skill` as `artifactory` in the skills folder of each agent they use (`~/.claude/skills/`, `~/.codex/skills/`).
5. **A line in their standing instructions** (`CLAUDE.md`, `AGENTS.md`), so it happens without being asked:
   > Every page you make for me goes to Artifactory (the `artifactory` skill), and you wait for my notes in the background.
6. **HTML files open in it.** Ask: *Should HTML files you click open here instead of your browser? Websites stay in the browser.* If yes:
   ```bash
   artifactory setup --html
   ```
   `artifactory setup --undo` gives them back to what had them before.
7. **A key.** Find one that is free (`hyprctl binds`) and offer it. In `~/.config/hypr/bindings.lua`:
   ```lua
   o.bind("SUPER + ALT + P", "Artifactory", "artifactory")
   ```
8. **What they already have.** Offer `artifactory gather FOLDER`, which files the pages with notes from the last 60 days under Done, where search finds them.

Finish by handing over a small page that says what you set up, with one question on it, so they press Enter once and see it reach you.
