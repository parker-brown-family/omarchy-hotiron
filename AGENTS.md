# Hotiron

What it does: `README.md`. What agents are told: `skill/SKILL.md`.

- **Their notes come first.** Nothing is written into a page except its notes blocks, a backup is kept before each write, and a note that can't be saved is kept and said so. `tests/test_pages.py` compares bytes.
- **A page is not trusted.** It can show files and save its own notes. It can't read a file, send anything, or reach the window. `lib/hotiron/serve.py` holds the rule, `tests/test_serve.py` and the trap page in `tests/test_window.py` hold it to that. Never turn on the engine's `localContentCanAccessFileUrls`: it lets a page read every file the person owns.
- **Only a person sends.** Ctrl+Shift+Enter and the send button lead there, through the window's own address. No command, IPC call or program argument leads to a send: Terminal Delight types what comes from here on that promise. The window starts with a ticket that works once and trades it for that address.
- `lib/hotiron/doors.py` is how words reach an agent that isn't waiting. A door that can't tell whether the agent is asking a question never presses Enter. The reading of Terminal Delight's answers follows its `docs/security/terminal-input.md`.
- **What is dragged or grown out of a page** is looked up by the window from what was pressed. The page never hears the path (`Desk.media`). Copies of pictures that live inside a page are kept in the state folder's `carried/`.
- **An answer is handed over once**, and never reported as delivered unless an agent took it.
- **Nothing about one person goes in this repository.** Tests and pictures use invented pages.
- The look and the keys follow the Do Everything Strap. A key that works is listed in `window/keys.js`, which the keys card (F1) and the settings book both read.
- A change to what `bin/hotiron` accepts changes `skill/SKILL.md` in the same commit.
- `lib/hotiron/brief_format.py`, `reading.py` and `web/forward.js` are made by `tools/vendor-briefing.py` from the briefing skill. Change them there.
- No symbolic links: Omarchy refuses to install a plugin that holds one.
- Never open the window on someone's desktop to check work. `python3 -m unittest discover -s tests` drives the real one on a private display. Start Xvfb with a number, never with `-displayfd`, which takes `:0` from the desktop.
