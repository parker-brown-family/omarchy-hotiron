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
| **Ctrl+Shift+Enter** | Send your notes to the agent, with the one you are writing. Once it has them, the page goes to *In flight* and the next page that needs you opens |
| **Tab** | The passage on screen, then the next one |
| **Enter** | Write a note on that passage |
| **Ctrl+Enter** | Add the note. With none open, start one on what is on screen |
| **Ctrl+V** in a note | Paste a picture into it |
| **Alt+←** **→**, or the mouse's side buttons | The page you were on before, closed or not |
| **Ctrl+G** | Go to the agent that made this page |
| **Ctrl+P** | Pin this page for your full attention, out of the line |
| **Shift+A** on the cards, or click the agent button | A new agent in Terminal Delight, in this page's project, ready for you to type |
| **A** on the cards, or drag the agent button onto a card or the page | A new agent that picks that page up, told what it asks and your notes on it. **Esc** while you carry it puts it back |
| Drag the agent button onto a project's name, or onto **HOTIRON** | A new agent in that project, or in Hotiron itself, ready for you to type |
| Click a picture, or **Z** | It fills the window. Again, and it goes back. F11 gives it the whole screen |
| **,** **.** | The picture or film before or after this one on the page, round and round. With none open, **.** opens the first and **,** the last. **Esc** puts it back |
| Click a film | It plays with its sound on, even when the page muted it. Clicked while it plays aloud, it pauses |
| Drag a picture, a film, a sound, or a link to a PDF or an office file | Into any other program: a folder, a chat, a mail, an upload box in your browser |
| Click a link to a PDF | It opens over the page. Drag it, from anywhere on it, into any program. **O** opens it in your PDF program, to select words or print. **Esc** puts it away |
| **Space** on the cards, **Ctrl+D** anywhere | Done with this page |
| **Esc**, **Enter** | From the page to the cards, and back in |
| **Ctrl+Shift+F**, or **/** | Find any page by its file's name or any word in it. A few letters of the name will do: `mktbrf` finds *market-brief.html*. **Enter** goes to it |
| **Ctrl +** **–** **0**, or Ctrl and the wheel over the page | The page bigger, smaller, as made |
| **Alt +** **–** **0**, or Ctrl and the wheel over the frame | The frame round the page bigger, smaller, as made. The page stays sharp |
| **Ctrl+Shift+H** | Keep the window where it is now, this size |
| **Ctrl+,** | Settings |
| **F1** | All of them. Type to find one: `cpy nts` finds *Copy your new notes*. **Esc** clears, then closes |

## Hands

With a camera you can read without touching anything. Press **Ctrl+H** to turn it on. It is off each time the window opens, and a red lamp shows while it is on.

| | |
|---|---|
| **Open hand**, held still | It wakes. The nearest passage lights as you move |
| **Pinch and pull** | Scroll. Let go while moving and the page glides |
| **Pinch** | Choose the lit passage |
| **Pinch again** | Open a note on it, to type or to say |
| **Thumb up** | Keep the note. One you are saying is written down first |
| **Thumb down** | Drop it |
| **Lower your hand** | It sleeps |
| **Ctrl+M** | Let a note open the microphone, or stop that |
| **Esc** | Camera and microphone off, before anything else Esc does |

No gesture sends your notes. That stays with Ctrl+Shift+Enter and the send button.

The first time, it fetches Google's hand recogniser (17 MB) and checks it. The camera picture is read in a view of its own, which can't reach the network, and is never saved. No page is told that a hand is there. The camera goes off by itself after three minutes without a hand.

Hands work without the microphone: type the note and put your thumb up. Press **Ctrl+M** to say it instead. The microphone then opens when a pinch starts a note, closes when the note ends, and is off again the next time you turn hands on.

[Voxtype](https://voxtype.io), Omarchy's dictation, is what listens, exactly as you have set it up. If you have pointed Voxtype at a server, your voice goes there, and it may go while you are still speaking, so a thumb down drops the note but not what was already sent. Hotiron never hears the sound. It is handed the words in a small file in memory, and deletes it once they are in your note.

To try it from a copy of this repository, beside an installed Hotiron:

```bash
tools/try-hands
```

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
| Its terminal has closed | A Claude Code or Codex conversation that made the page opens again in a new Terminal Delight tab, in the folder it worked in, with your notes as its first message |
| It is open, and its pane can't take them | A new agent starts from a copy of its conversation in a new Terminal Delight tab, with your notes as its first message. The one that made the page is left as it is |
| You opened the page yourself, so no agent handed it over | Hotiron looks for the Claude Code or Codex conversation that wrote it or showed it to you, if the page is less than three days old, and the notes go there |
| No conversation to open | A new agent opens in Terminal Delight, told the page and your notes |
| Terminal Delight isn't running | The notes go on your clipboard, and are kept for its next `hotiron news` |

The send button says which of these a press will do before you press it, and its hover card says where. If your notes can't go there after all, nothing else is started: a card names the agent, the conversation and the folder they could go to instead, and waits for your yes. If any of those has changed by the time you say it, the card asks again with what it is now. **Esc** keeps them, on your clipboard and for the next agent that runs `hotiron news` in the page's folder. To have a send always land without the question, choose *straight away* in Settings, Sending, or put `new_agent = "straight"` at the top of `~/.config/hotiron/config.toml`.

Send once, write another note, and send again: only the new one goes, with a line saying so.

Once the agent has your notes, the strike plays and the page goes to *In flight*, and the page that needs you most opens in its place. Press **Esc** during the strike to stay on the page. Notes that go to an agent being woken or started are struck too; then a card on the same page says where they went. Notes that went nowhere are on your clipboard, and the page stays open until you leave it.

## The page keeps the record

When you send a page or call it done, Hotiron writes that into the page file itself, on its notes block:

```html
<script type="application/json" id="report-notes" data-format="1" data-label="sent to Claude, 3 notes, 2026-12-17 14:02 UTC">
```

`done, 2026-12-17 14:05 UTC` when you finished with it. Nothing else in the file changes, the notes stay as they were, and **Ctrl+Z** after *done* puts back what it said before. A Markdown page's label is kept beside its notes, in Hotiron's own folder.

## A new agent for a page

The **new** button with the agent sign, at the top, works as it does on the [Do Everything Strap](https://github.com/parker-brown-family/omarchy-do-everything-strap). Click it and an agent opens in Terminal Delight, in the open page's project, waiting for you. Drag it onto a card, or onto the page, and let go: a new agent opens there that picks that page up. It is told the page's path, what it asks you and every note you wrote on it. The page's own agent is left as it was.

While you carry it, the list holds still, what a drop would pick up is lit, and the foot says what letting go does. **Esc** puts it back.

The agent is the one the Strap opens (`~/.config/strap/agent`), else Omarchy's default. It opens in the Terminal Delight the page's agent is in, else the one on workspace 1. With no Terminal Delight running, nothing opens and the foot says so. Only a click or a drop opens one: a page can't. Opened from the bar, Hotiron tells Terminal Delight, through the Omarchy shell, that you pressed it, so it opens without asking you again.

## Pages that need more than a look

Some pages are a quick yes or no. Some need an hour. Press **Ctrl+P** and the page leaves the line for a pile of its own, **Pinned**, and the count on the bar goes down. Its agent can't put it back in the line. It stays until you send notes from it, finish it or unpin it.

## Your time

Hotiron counts the time each passage is in front of you, only while the window is in use, and the time you spend writing on it. A brief made with the briefing skill keeps its reading time inside the file. The rest is in Hotiron's own list on your computer.

```bash
hotiron time
```

## What a page can do

A page can show the files beside it, as in a browser, and nothing from the web: no picture, script, font or request of its own leaves your machine, so nothing in it can carry your notes anywhere before you send them. The one exception is an app running on this machine that the agent named when it handed the page over (`hotiron add PAGE --app http://127.0.0.1:9174`): the page can show that app in a frame. A page can pass its app what is on it, your notes too, and the app is a program of its own that can do what it likes with them, so the app stays out of the page until you say yes, once for each page. Inside Hotiron neither of them can reach the web. A link you press to a website or a mail address opens nothing by itself: a card shows the whole address, exactly as it would be opened, since a page can write your notes into one. It opens on your yes. Either card has a button that stops it asking again, and Settings, Reading brings it back. A link opens without the card only when its address is written in the page's own file: one a script made up is always shown to you first. **Ctrl+B**, which opens the page itself in your browser, asks too: there the page can reach the web, and your notes are in its file. Without the page engine Hotiron opens no page, and says what to install. A page can't read your files, use your camera, microphone or location, see your hand, start a program or an agent, or send your notes. Each page has an address of its own on your machine, and only the window can open it.

Hotiron itself sends nothing anywhere. Turning hands on for the first time downloads the recogniser. The list is in `~/.local/state/hotiron`, with each page as it was before Hotiron first wrote notes into it, and its last eight versions.

## When the graphics card is busy or full

On an NVIDIA card, a page drawn with the card blinks while another program keeps the card busy. So there Hotiron draws pages without the card, and a film or a heavy page uses more of the processor. To draw pages with the card, put this in `~/.config/hotiron/config.toml`, then close and open Hotiron:

```toml
draw = "card"
```

Another program can also fill the card's memory, and a page drawn with it then flashes or goes blank. With `draw = "card"` and less than 1 GB free, Hotiron still draws pages without the card from the start. If the card lets a page go later, the page is covered and opened again without it, on the note you were writing. Close and open Hotiron to go back to the card. A window that crashes is opened again once, on the same page. What the last window said is in `~/.local/state/hotiron/window.log.1`.

## Settings

**Ctrl+,** opens them as a book over the window, or the *settings* button at the foot of the window does. Its pages run down the left: Sending, Reading, Window, Keys and Files, where Files says where each setting is kept. The open page's settings are on the right. Type to find any setting or key on any page; Enter goes to it. With nothing typed, **↑ ↓** choose a setting, **← →** change it, **Enter** presses its button, **Tab** turns the page and **Esc** closes. Each setting is kept where it was before:

| Setting | What it does | Kept in |
|---|---|---|
| Strike | How long the strike plays after a send the agent took: off (no anvil either), quick, 2, 3 or 5 seconds (5 to begin with) | `~/.local/state/hotiron/window.ini` |
| Frame | The frame round the page, bigger or smaller (**Alt +** **–** **0**) | `window.ini` |
| Page | The page itself, bigger or smaller (**Ctrl +** **–** **0**) | `window.ini` |
| Place | Where the window opens, and **Keep it here** (**Ctrl+Shift+H**) | `~/.local/state/hotiron/place.json` |
| When its agent can't take them | *Ask first*, to begin with, or *straight away*: whether a send that can't go where the button said asks before another agent is opened | `~/.config/hotiron/config.toml`, as `new_agent` |
| Links you click | *Ask first*, to begin with, or *straight away*: whether a link to a website or a mail address opens after a card has shown its address, or on the click. An address a script made up is always shown first | `~/.config/hotiron/config.toml`, as `links` |
| Apps in a page | *Ask first*, to begin with, or *straight away*: whether a running app shows in its page after your yes, once for each page, or as the page opens | `~/.config/hotiron/config.toml`, as `apps` |
| Opens on | While no place is kept: the upright screen, or wherever you are | `~/.config/hotiron/config.toml`, as `screen` |

Each card shows the first words of its page's title, cut at the first comma or colon, and along its top edge a strip with what the agent that made the page is doing and how much it holds, when Terminal Delight can say. The bar over the open page has the whole title, and the page's file: click it to copy where it is. **1** to **9** on the cards open the card in that place; its tooltip says which.

On a wide window the piles and projects are in one row across the top, and the cards stand down the left under it. You can drag their edge. That and folding the cards (**F2**) are kept in `window.ini` too.

Put the window where you want it among your tiles, at the size you want, and press **Ctrl+Shift+H**. From then on it opens there, and `hotiron` brings it back there and gives it the keyboard, with the other windows making room. Hotiron keeps its screen, its workspace, the side of the screen it stands on and its height or width. To call it up with a key, add this to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + H", "Hotiron", "hotiron")
```

Until you keep a place, it opens on the upright monitor when you have one. To open it wherever you are, put this in `~/.config/hotiron/config.toml`:

```toml
screen = "here"
```

Sending strikes the window: it lies down, an anvil drops on it, the hammer whips down and bends the hot iron, the glass shatters into the piece of your wallpaper behind it and welds back as the next page, in your theme's colours. It needs `qt6-quick3d` (`omarchy pkg add qt6-quick3d`, 21 MB); without it, a card says what happened. Any key or click skips it. Its settings, with their defaults:

```toml
[strike]
on = true        # false: the card alone
words = true     # the word after the smash: STRUCK, and who has the notes, or SENT while they are on their way
style = "glitch" # "glitch": torn signal; "glow": the quiet glowing word
look = "steel"   # "steel": a forged anvil; "plastic": a moulded toy under hard lamps
hold = 2.25      # 0.5 to 3 s the word stays, at pace 1
clunks = 4       # 1 to 4: the anvil landing and bouncing
strikes = 2      # 1 to 5 blows: the first is a tap to find the place, the last one bends the iron and smashes. 1: the smash alone
swing = 1.0      # 0.06 to 2 s: the hammer coming down
gap = 2.0        # 0.2 to 3.5 s between blows: the rebound, the lift and the swing. Never less than swing + 0.2
gone = 0.5       # 0.15 to 1.5 s broken before the pieces come home
rebuild = 1.95   # 0.5 to 2.5 s: the pieces home, the weld, the window standing up
pace = 1.54      # 0.5 to 2: speed, every time above at once; 2 is twice as fast
tilt = 26        # 0 to 75 degrees the window lies back
shake = 2.0      # 0 to 2
sparks = 1.55    # 0 to 2
flash = 1.8      # 0 to 2
```

A value out of its range is ignored and the default stands. Every one of these is also on the settings card's Sending page (Ctrl ,), within the same ranges: a switch for `on` and `words`, a choice for `style`, and a stepper with "as tuned" for each number. A change there rewrites only that one line of the file.

## Removing it

```bash
hotiron setup --undo
```

And, if you had your agents' turns checked:

```bash
hotiron setup --check --undo
```

```bash
omarchy plugin remove brownfamilysports.hotiron
```

Your notes stay in your pages.

## Credits

MIT. [markdown-it](https://github.com/markdown-it/markdown-it) (MIT) draws Markdown, and [IBM Plex Sans](https://github.com/IBM/plex) (OFL) is its type. Hands are read by [MediaPipe](https://github.com/google-ai-edge/mediapipe) (Apache-2.0, fetched, not included). The films its tests play are drawn with [three.js](https://github.com/mrdoob/three.js) (MIT) from the hand in [WebXR Input Profiles](https://github.com/immersive-web/webxr-input-profiles) (MIT, © 2019 Amazon), and no camera or person is in them. The notes format and its tests come from the briefing skill.
