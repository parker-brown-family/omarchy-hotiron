# Hotiron

What it does: `README.md`. What agents are told: `skill/SKILL.md`.

- **Their notes come first.** Nothing is written into a page except its notes blocks, a backup is kept before each write, and a note that can't be saved is kept and said so. `tests/test_pages.py` compares bytes.
- **A page is not trusted.** It can show files and save its own notes. It can't read a file, send anything, or reach the window. `lib/hotiron/serve.py` holds the rule, `tests/test_serve.py` and the trap page in `tests/test_window.py` hold it to that. Never turn on the engine's `localContentCanAccessFileUrls`: it lets a page read every file the person owns.
- **The camera belongs to one view.** `web/hands/` has an address of its own, there only while hands are on, and it may reach nothing else: the recogniser tries to report to Google, and `lib/hotiron/hands.py` stops it. No page is told where a hand is, and no gesture sends. The camera waits for Ctrl+H and the microphone for Ctrl+M, every time, and a lamp shows over everything while either is on. `tests/test_hands.py` holds that. Never point a test at a real camera or a real microphone: the rig plays a film and stands in for `voxtype`.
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
- **The copy Hotiron runs from moves only at a release.** The installed plugin runs the main checkout, so a commit there changes the window someone is using. Work in a worktree on a branch of your own; one release branch gathers the work, and the checkout is fast-forwarded to it once the person says go. A release that changes `Service.qml` ends with `omarchy-restart-shell`, with the window shut: the shell keeps the service it loaded, and its plugin reload reuses the old code, so until then Terminal Delight asks the person about every agent-button press.
