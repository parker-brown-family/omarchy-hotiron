---
name: artifactory
description: Hand every page you make for a person to Artifactory, the window where they read it, write on it and press Enter to send their notes back to you. Use each time you finish an HTML or Markdown page a person should read (a brief, a report, a review, a plan, a comparison, a mockup), instead of opening a browser or printing a file link and stopping; when they ask what is waiting for them, or for a page from before; when your run starts in a project, to collect answers; and on /artifactory setup. Not for code, data files, or notes you keep for yourself.
argument-hint: a page, or setup
---

# Artifactory

The person reads your pages in one window. Each page you hand over waits there as a card until they answer it or call it done, so the stack is their to-do list with you. They write on the page itself, the notes are saved into the file, and Enter sends the new ones to you.

No `artifactory` command on this machine, or `/artifactory setup`: follow `setup.md` beside this file.

## Hand over a page

Finish and check the page first. Then:

```bash
artifactory add /abs/path/page.html --ask "Pick one of the two prices" --wait
```

**Run it in the background**, the way you run anything that takes long (in Claude Code, `run_in_background: true`), and end your turn as usual. It exits when they press Enter, and its output is their notes. Treat them as a message typed to you: do what they say.

If your program can't wake you when a background command ends, leave off `--wait` and run `artifactory news` at the start of your next turn. Never hold your turn open to wait.

- **`--ask`** is the one line they see above the page: what you need from them, in their terms. "Pick one of the two prices", never "Please review". Leave it off when you need nothing.
- **`--follows OLD.html`** when this page answers their notes on an older one. The old card is marked done.
- **Hand over one page per piece of work.** A card that needs nothing from them makes the others easier to ignore. Supporting files are links inside the page.
- **The same file again** brings its card back to the pile that needs them. Keep their notes when you rebuild a page: they are in the `report-notes` block of the file.
- Say in your reply that the page is in Artifactory, and give its path. Never open the window yourself, and never open the page in a browser as well.

## What comes back

```text
NOTES — /home/you/shop/price.html
2 new, after 1 you already have. Each [anchor] is an element id in that file.

[sec-price] Price  ✓ concur
  · Too high for the first month
```

An anchor is the element the note was written on. On a Markdown page it is the line, as `[L12]`. `✓ concur` means they agreed with that passage. Only new notes are sent, so act on all of them. A note on sound or video can open with the part it means, as `[film.mp4 0:14.00–0:21.00; still 0:17.42 box 32%,10% to 58%,40%]`: a range of that file, then single frames of it, each with boxes given as left,top to right,bottom in percent of the frame. Look at that range and those frames before you answer (`ffmpeg -ss 17.42 -i film.mp4 -frames:v 1 still.png`).

When you have answered on a new page, hand that over with `--follows`. When the notes only needed work, do it, then `artifactory add` the same page if they should look again, or `artifactory done PAGE` if not.

## The rest

| Command | What it does |
|---|---|
| `artifactory news` | Notes nobody picked up, for pages made in this folder or below. Each is given once |
| `artifactory notes PAGE` | Every note on a page, sent or not |
| `artifactory wait PAGE` | Wait again, after your listener was stopped |
| `artifactory list WORDS` | Pages with these words in them, done ones too |
| `artifactory done PAGE` | Take a card off their stack, when they said so or the page no longer matters |

Never write in its database, and never mark a page done because you finished it: they finish it.
