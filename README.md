# Artifactory

Your agents make pages: briefs, reports, plans, comparisons. Artifactory is where you read them. Write on a page, press **Enter**, and your notes go back to the agent that made it.

![A page open in Artifactory, with the belt of waiting pages above it](docs/img/page.webp)

Every page an agent hands you waits on the belt until you answer it or call it done. Your notes are saved into the HTML file as you write them, so they are there tomorrow, in any browser and for any agent.

It is a plugin for [Omarchy](https://omarchy.org), and it wears the theme you are using.

## Install

```bash
omarchy plugin add https://github.com/parker-brown-family/omarchy-artifactory --enable
```

Then paste this to Claude Code, Codex or whichever agent you use:

```text
Read ~/.config/omarchy/plugins/brownfamilysports.artifactory/skill/setup.md and set Artifactory up for me.
```

It adds the page engine (`qt6-webengine`, about 280 MB), links the skill, and asks whether HTML files should open here instead of your browser. Websites stay in your browser.

## Keys

| | |
|---|---|
| **Enter** | Send your notes to the agent |
| **Ctrl+Enter** | Add the note you are writing |
| **Space** on the belt, **Ctrl+D** anywhere | Done with this page |
| **Esc**, **↓** | From the page up to the belt, and back down |
| **←** **→** | Along the belt. With Alt, from the page |
| **/** | Find any page by any word in it |
| **F1** | All of them |

## Pages

- **HTML** is drawn by Chromium's engine: scripts, animation, WebGL, MP4 (H.264), WebM and AV1 video, MP3, AAC, Opus, Vorbis, FLAC and WAV sound. H.265 is not supported.
- **A brief made with the [briefing skill](https://github.com/parker-brown-family/agent-skills)** keeps its own note buttons and saves straight into its file.
- **Any other HTML page** takes notes too: point at a passage and press **+**, or select words.
- **Markdown** is drawn in your theme's colours. Notes on it are kept in Artifactory, with line numbers, and your `.md` file is never changed.

## How your notes reach the agent

The agent hands a page over with `artifactory add PAGE --wait` and leaves that running in the background. When you press Enter the command ends with your notes as its output, which wakes the agent. Claude Code works this way today.

When no agent is waiting, the window says so and puts your notes on the clipboard. They are also kept for the agent's next `artifactory news`.

## What a page can do

A page can show the files beside it and load things from the web, as in a browser. It can't read your files, use your camera, microphone or location, start a program, or send your notes. Each page has an address of its own on your machine, and only the window can open it.

Artifactory itself sends nothing anywhere. The list is in `~/.local/state/artifactory`, with the last eight versions of each page it wrote notes into.

## Settings

It opens on the upright monitor when you have one. To open it wherever you are, put this in `~/.config/artifactory/config.toml`:

```toml
screen = "here"
```

## Removing it

```bash
artifactory setup --undo
```

```bash
omarchy plugin remove brownfamilysports.artifactory
```

Your notes stay in your pages.

## Credits

MIT. [markdown-it](https://github.com/markdown-it/markdown-it) (MIT) draws Markdown, and [IBM Plex Sans](https://github.com/IBM/plex) (OFL) is its type. The notes format and its tests come from the briefing skill.
