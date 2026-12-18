# Hotiron

Your agents make pages: briefs, reports, plans, comparisons. Hotiron is where you read them. Write on a page, press **Ctrl+Shift+Enter**, and your notes land in the prompt of the agent that made it.

![A page open in Hotiron, with the belt of waiting pages above it](docs/img/page.webp)

Every page an agent hands you waits on the belt until you answer it or call it done. Your notes are saved into the HTML file as you write them, so they are there tomorrow, in any browser and for any agent.

It is a plugin for [Omarchy](https://omarchy.org), and it wears the theme you are using.

## Install

```bash
omarchy plugin add https://github.com/parker-brown-family/omarchy-hotiron --enable
```

Then paste this to Claude Code, Codex or whichever agent you use:

```text
Read ~/.config/omarchy/plugins/brownfamilysports.hotiron/skill/setup.md and set Hotiron up for me.
```

It adds the page engine (`qt6-webengine`, about 280 MB), links the skill, and asks whether HTML files should open here instead of your browser. Websites stay in your browser.

## Keys

| | |
|---|---|
| **Ctrl+Shift+Enter** | Send your notes to the agent, with the one you are writing |
| **Tab** | The passage on screen, then the next one |
| **Enter** | Write a note on that passage |
| **Ctrl+Enter** | Add the note. With none open, start one on what is on screen |
| **Ctrl+V** in a note | Paste a picture into it |
| **Alt+←** **→**, or the mouse's side buttons | The page you were on before, closed or not |
| **Ctrl+G** | Go to the agent that made this page |
| **Ctrl+P** | Pin this page for your full attention, out of the line |
| Click a picture, or **Z** | It fills the window. Again, and it goes back. F11 gives it the whole screen |
| Drag a picture, a film or a sound | Into any other program: a folder, a chat, a post in your browser |
| **Space** on the cards, **Ctrl+D** anywhere | Done with this page |
| **Esc**, **Enter** | From the page to the cards, and back in |
| **/** | Find any page by any word in it |
| **F1** | All of them |

## Pages

- **HTML** is drawn by Chromium's engine: scripts, animation, WebGL, MP4 (H.264), WebM and AV1 video, MP3, AAC, Opus, Vorbis, FLAC and WAV sound. H.265 is not supported.
- **A brief made with the [briefing skill](https://github.com/parker-brown-family/agent-skills)** keeps its own note buttons and saves straight into its file.
- **Any other HTML page** takes notes too: point at a passage and press **+**, press Tab, or select words.
- **Markdown** is drawn in your theme's colours. Notes on it are kept in Hotiron, with line numbers, and your `.md` file is never changed.

## How your notes reach the agent

Hotiron tries these in order, and says which one it was:

| Where the agent is | What happens |
|---|---|
| It left `hotiron add PAGE --wait` running | The command ends with your notes as its output, which wakes Claude Code |
| [Terminal Delight](https://github.com/parker-brown-family/terminal-delight) | The notes are typed into its prompt and sent, as soon as it is at rest. Needs a version with *Notes from Hotiron*, switched on under Settings, Sharing & access |
| [Herdr](https://herdr.dev) | Prompted through Herdr |
| [T3 Code](https://t3.codes) | Sent to its thread |
| tmux | The notes are put in its prompt, and you press Enter there. tmux can't tell whether the agent is asking you a question |
| Anywhere else | The notes go on your clipboard, and are kept for its next `hotiron news` |

Send once, write another note, and send again: only the new one goes, with a line saying so.

## Pages that need more than a look

Some pages are a quick yes or no. Some need an hour. Press **Ctrl+P** and the page leaves the line for a pile of its own, **Pinned**, and the count on the bar goes down. Its agent can't put it back in the line. It stays until you send notes from it, finish it or unpin it.

## Your time

Hotiron counts the time each passage is in front of you, only while the window is in use, and the time you spend writing on it. A brief made with the briefing skill keeps its reading time inside the file. The rest is in Hotiron's own list on your computer.

```bash
hotiron time
```

## What a page can do

A page can show the files beside it and load things from the web, as in a browser. It can't read your files, use your camera, microphone or location, start a program, or send your notes. Each page has an address of its own on your machine, and only the window can open it.

Hotiron itself sends nothing anywhere. The list is in `~/.local/state/hotiron`, with the last eight versions of each page it wrote notes into.

## Settings

On a wide window the cards stand down the left, and you can drag the edge. It opens on the upright monitor when you have one. To open it wherever you are, put this in `~/.config/hotiron/config.toml`:

```toml
screen = "here"
```

Sending strikes the window: it lies down, an anvil drops on it, the hammer strikes the iron, the glass shatters into your wallpaper and welds back as the next page, in your theme's colours. It needs `qt6-quick3d` (`omarchy pkg add qt6-quick3d`, 21 MB); without it, a card says what happened. Any key or click skips it. Its settings, with their defaults:

```toml
[strike]
on = true        # false: the card alone
words = true     # "STRUCK" in the void after the smash
clunks = 4       # 1 to 4: the anvil landing and bouncing
strikes = 3      # 1 to 5 blows; the last one smashes
swing = 0.16     # 0.06 to 0.4 s: the hammer coming down
gap = 0.36       # 0.2 to 0.9 s between blows
gone = 0.47      # 0.15 to 1.5 s broken before the pieces come home
rebuild = 1.35   # 0.5 to 2.5 s: the pieces home, the weld, the window standing up
pace = 1.0       # 0.5 to 2: every time above at once
tilt = 56        # 0 to 75 degrees the window lies back
shake = 1.0      # 0 to 2
sparks = 1.0     # 0 to 2
flash = 1.0      # 0 to 2
```

A value out of its range is ignored and the default stands.

## Removing it

```bash
hotiron setup --undo
```

```bash
omarchy plugin remove brownfamilysports.hotiron
```

Your notes stay in your pages.

## Credits

MIT. [markdown-it](https://github.com/markdown-it/markdown-it) (MIT) draws Markdown, and [IBM Plex Sans](https://github.com/IBM/plex) (OFL) is its type. The notes format and its tests come from the briefing skill.
