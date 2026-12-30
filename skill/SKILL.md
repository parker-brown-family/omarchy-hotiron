---
name: hotiron
description: Hand every page you make for a person to Hotiron, the window where they read it, write on it and send their notes back to you. Use each time you finish an HTML or Markdown page a person should read (a brief, a report, a review, a plan, a comparison, a mockup), instead of opening a browser or printing a file link and stopping; when they ask what is waiting for them, or for a page from before; when your run starts in a project, to collect answers; and on /hotiron setup. Not for code, data files, or notes you keep for yourself.
argument-hint: a page, or setup
---

# Hotiron

The person reads your pages in one window. Each page you hand over waits there as a card until they answer it or call it done, so the stack is their to-do list with you. They write on the page itself, the notes are saved into the file, and Ctrl+Shift+Enter sends the new ones to you.

No `hotiron` command on this machine, or `/hotiron setup`: follow `setup.md` beside this file.

## Hand over a page

Finish and check the page first. Then:

```bash
hotiron add /abs/path/page.html --ask "Pick one of the two prices" --wait
```

**Run it in the background**, the way you run anything that takes long (in Claude Code, `run_in_background: true`), and end your turn as usual. It exits when they send, and its output is their notes. Treat them as a message typed to you: do what they say. Never detach it in the shell instead, with `( … & )`, `nohup` or `setsid`: nothing would wake you when it ends, so `--wait` refuses to start that way.

Never send its output to `/dev/null` either: `--wait` refuses that too, since their notes would be thrown away. Those two are all Hotiron can check. It can't know whether anyone reads the file or pipe the notes are printed to, and it records them as delivered once they are printed, so wait only where you will read the output when the command ends.

If your program can't wake you when a background command ends, leave off `--wait` and run `hotiron news` at the start of your next turn. Never hold your turn open to wait.

If your terminal has closed by the time they send, Hotiron opens your conversation again (Claude Code and Codex) in the folder you worked in, and its first message names a file holding their notes. Read it and carry on.

- **`--ask`** is the one line they see above the page: what you need from them, in their terms. "Pick one of the two prices", never "Please review". Leave it off when you need nothing.
- **`--follows OLD.html`** when this page answers their notes on an older one. The old card is marked done.
- **Keep the page in a folder that lasts**, such as the project's `docs/`. `hotiron add` refuses one in `/tmp`, `/var/tmp` or your scratch folder there: those are emptied without warning, and their notes are saved in the page.
- **`--app http://127.0.0.1:PORT`** when the page shows a running app in a frame, once for each app. A page reaches nothing you haven't named here, so without it the frame stays empty, and `add` refuses a page that seems to need it. The person is asked before it shows, once for each page. Keep the app running while they read; its live-reload socket doesn't work here. `--no-app` says the page shows none.
- **Everything the page shows lives beside it or inside it.** Hotiron loads nothing from the web: a script, font or picture from another site stays blank. A link to the web opens in the person's browser once they have seen its address and said yes, or at once if they have asked for that. Write its whole address in the page: one your script builds is always shown to them first.
- **Hand over one page per piece of work.** A card that needs nothing from them makes the others easier to ignore. Supporting files are links inside the page.
- **A PDF or an office file they will send to somebody: link the file itself from the page.** They drag the link, or the open PDF, straight into a chat, a mail or an upload box.
- **The same file again** brings its card back to the pile that needs them. Keep their notes when you rebuild a page: they are in the `report-notes` block of the file.
- **The page says what they did with it.** When they send it or finish it, the `report-notes` block's tag carries `data-label="sent to Claude, 3 notes, 2026-12-17 14:02 UTC"` or `data-label="done, …"`. Read it to see where a page stands. Leave it alone: it is theirs.
- Say in your reply that the page is in Hotiron, and give its path. Never open the window yourself, and never open the page in a browser as well.

**Your turn may be checked.** Where the person said yes to it (`hotiron setup --check`), Hotiron looks at each turn as it ends. If you showed them a page with `open_document` or `declare_deliverable`, or linked an HTML file you wrote in that turn, and no agent handed it over, you are sent back once with the command to run. It reads your turn and the stack, changes neither, and never holds a turn twice. A page that isn't for them to read needs no card: say so and end your turn.

## What comes back

```text
NOTES — /home/you/shop/price.html
2 new. Each [anchor] is an element id in that file.
Only what was added since the last send. The earlier ones (1) haven't changed, so carry on with them and take this on top.

[sec-price] Price  ✓ concur
  · Too high for the first month
```

An anchor is the element the note was written on. On a Markdown page it is the line, as `[L12]`. `✓ concur` means they agreed with that passage. Only new notes are sent, so act on all of them. A note on sound or video can open with the part it means, as `[film.mp4 0:14.00–0:21.00; still 0:17.42 box 32%,10% to 58%,40%]`: a range of that file, then single frames of it, each with boxes given as left,top to right,bottom in percent of the frame. Look at that range and those frames before you answer (`ffmpeg -ss 17.42 -i film.mp4 -frames:v 1 still.png`). `[picture /path.png]` is a picture they pasted: open it before you answer. The notes can also arrive typed into your prompt, when your background command has ended; treat them the same.

When they mark the page done instead, your command ends with one line saying so. If it says notes were left on the page unsent, `hotiron notes PAGE` shows them. They did not send those, so read them as what they were thinking, not as something they asked you to do.

When you have answered on a new page, hand that over with `--follows`. When the notes only needed work, do it, then `hotiron add` the same page if they should look again, or `hotiron done PAGE` if not.

## The rest

| Command | What it does |
|---|---|
| `hotiron news` | Notes nobody picked up, for pages made in this folder or below. Each is given once |
| `hotiron notes PAGE` | Every note on a page, sent or not |
| `hotiron wait PAGE` | Wait again, after your listener was stopped |
| `hotiron list` | What is waiting. `pinned` is a page they put aside for their full attention: leave it there, and don't ask about it |
| `hotiron time PAGE` | Which passages they had time to read and which they scrolled past. Read it before you write the next page |
| `hotiron list WORDS` | Pages with these words in them, done ones too |
| `hotiron done PAGE` | Take a card off their stack, when they said so or the page no longer matters |

Never write in its database, and never mark a page done because you finished it: they finish it.
