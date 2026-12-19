# The send finds its agent

Grade 5/10: one surface (the send press), guarded and cheap to undo, but notes sent to the wrong place could go unnoticed. One plan, decided by the agent (Parker handed the gates over on 2026-12-14).

## Product

Parker, on 2026-12-18: *"if the AGENT PROCESS is dead... this should start a new agent... WAKE the agent needs to be the context... Wake and Send? ... Send to new agent... kill the hotkey on the button and the hover tooltip will show this... we know ahead of time if the send will be blocked and getting blocked is bad... this should all happen AUTOMATICALLY WITH NO INPUT AFTER HITTING SEND."*

Today a send to an agent whose pane has closed is refused, the notes are copied to the clipboard and kept for later. Of 48 sends so far, 7 ended that way.

The button says, before the press, what the press will do:

| What Hotiron knows of the page's agent | Button | What a press does |
|---|---|---|
| open in Terminal Delight, or can't tell | Send 2 notes | as today |
| asleep in Terminal Delight | Wake and send 2 notes | as today: Terminal Delight wakes it and types the notes |
| its pane is gone, and its conversation is on disk | Wake and send 2 notes | its own conversation reopens in a new Terminal Delight tab, in the folder it worked in, with the notes as its first prompt |
| no agent known, or one that can't be reopened | Send 2 notes to a new agent | a new agent opens, told the page and the notes, as the agent button's drop does |

The key badge leaves the button. Its hover card says what the press will do, where, and the key.

Measure: a send to a closed agent ends with that agent holding the notes, with no question asked, in the rig and in use.

## Architecture

- `lib/hotiron/wake.py` (new): `conversation(page)` finds the conversation a page names: a Claude transcript `~/.claude/projects/*/<id>.jsonl` or a Codex rollout `~/.codex/sessions/*/*/*/rollout-*-<id>.jsonl`, and the folder it worked in, read from the transcript. The id must look like a UUID; the folder must exist. `route(page, state)` maps Terminal Delight's word for the agent to one of `send`, `wake`, `reopen`, `new`.
- `lib/hotiron/agent.py`: `open_agent` gains a resume: `omarchy-agent --inline --agent claude --session <id> --prompt "<first>"`, which `omarchy-agent` already supports for Claude and Codex. The notes go in a file of the person's own (as the pickup brief does), and the first prompt names it, under Terminal Delight's 400-character limit.
- `lib/hotiron/desk.py`: `hand()` reopens when Terminal Delight answers `gone` or no door exists, and the page's own agent process is not alive. A reopen Terminal Delight answers `opening` counts as delivered (the notes are in the agent's first prompt); `queued` (it asked the person) and a failure keep the notes held and copied, as today. A new `route` action feeds the button.
- `window/Strike.qml`, `window/Main.qml`: the label and the hover card come from the route, asked when a page opens and every few seconds while it is open.

Seams: Terminal Delight's `agent-state` and `deliver` (unchanged), its `request-tab` with the shell's vouch (unchanged, already used by the agent button), `omarchy-agent --session`, the transcripts on disk.

Security: only a press reaches a reopen, through the window's own address, as with every send. The session id comes from the agent that added the page and is checked against the UUID shape; the folder comes from the transcript and must be a directory; both go through `shlex.quote`. A conversation whose process is still alive elsewhere is never reopened, so no conversation runs twice.

Judgement surface: none. Each choice is a rule over what Terminal Delight and the disk say.

## Program design

- `wake.conversation(page) -> {"agent": "claude"|"codex", "session": str, "cwd": str} | None`
- `wake.route(page, state: dict | None) -> {"how": "send"|"wake"|"reopen"|"new", "agent": str, "folder": str}`
- `agent.reopen(page, text) -> {"state": "delivered"|"refused", "how": "reopen"|"new", "said": str}`

Tests, `tests/test_wake.py`:
- a Claude page's conversation is found with its folder; a Codex one too
- an id that is not a UUID, a transcript that is not there, a folder that is gone: nothing is found
- a conversation whose agent process is alive is not reopened
- each state routes as in the table
- a send Terminal Delight refuses as gone reopens the conversation in its folder with the notes, asks no question, and is recorded as sent
- a send to a page with no agent opens a new agent told the page and the notes
- a reopen Terminal Delight asks about keeps the notes held and copied
- the first prompt fits in 400 characters with a long title

Least sure of:
1. A resumed Claude may run on today's default model, not the one that wrote the page. `omarchy-agent` takes no model.
2. Whether a reopen that Terminal Delight answers `opening` should count as delivered. The agent hasn't read it yet, but it is its first prompt, which nothing else can take.

## Slices

1. `wake.py` with its tests (find, route).
2. The reopen in `hand()`, with the stand-in Terminal Delight.
3. The button and its hover card from the route.
