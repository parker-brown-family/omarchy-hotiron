"""Where a page's notes go when the agent that made it has no pane to type them into.

A Claude or Codex conversation keeps its transcript after its terminal closes, and `omarchy-agent --session`
opens it again. So an agent whose pane is gone is woken in its own conversation, in the folder it worked in,
and only a page with no conversation to wake goes to a new agent. The send button says which before the press."""
import glob, json, mmap, os, re
from pathlib import Path

from . import store

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
HARNESS = {"Claude": "claude", "Codex": "codex"}  # the harnesses omarchy-agent can resume by id
MOST_LINES = 400  # a transcript names its folder near the top
MOST_NEW = 20 << 20  # a new agent's transcript, a few minutes old, is smaller than this


def alive(page):
    """The page's own agent process is still running, wherever that is."""
    return bool(page.get("pid") and page.get("pid_started") and store.started(page["pid"]) == page["pid_started"])


def folder_in(transcript, read):
    try:
        with open(transcript, encoding="utf-8", errors="replace") as f:
            for _, line in zip(range(MOST_LINES), f):
                try:
                    cwd = read(json.loads(line))
                except (ValueError, AttributeError, TypeError):
                    continue
                if isinstance(cwd, str) and cwd:
                    return cwd
    except OSError:
        pass
    return None


def transcript(agent, session):
    """The file a conversation lives in, or None."""
    if agent == "claude":
        home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        found = sorted((home / "projects").glob(f"*/{session}.jsonl"))
        return found and (found[0], lambda e: e.get("cwd"))
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    found = sorted((home / "sessions").glob(f"*/*/*/rollout-*-{session}.jsonl"))
    return found and (found[0], lambda e: e["payload"]["cwd"] if e.get("type") == "session_meta" else None)


def holds(f, words, start=0):
    """Whether the file holds these words, from `start` on."""
    try:
        with open(f, "rb") as h:
            if os.fstat(h.fileno()).st_size <= start:
                return False
            with mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ) as m:
                return m.find(words.encode(), max(0, start - len(words.encode()))) >= 0
    except (OSError, ValueError):
        return False


def running(session):
    """Some program on this machine was started with this conversation's id: a resume of it is open somewhere."""
    for f in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            if session.encode() in Path(f).read_bytes():
                return True
        except OSError:
            continue
    return False


def conversation(page):
    """The conversation this page names, if it can be woken: {"agent", "session", "cwd", "transcript"}, else None.
    It must be the one that made the page (its transcript names the page), and one still running is not woken twice."""
    agent, session = HARNESS.get(page.get("agent") or ""), page.get("session") or ""
    if not agent or not UUID.fullmatch(session) or alive(page):
        return None
    found = transcript(agent, session)
    if not found or not holds(found[0], page.get("path") or "\0") or running(session):
        return None
    cwd = folder_in(*found)
    return {"agent": agent, "session": session, "cwd": cwd, "transcript": str(found[0])} if cwd and os.path.isdir(cwd) else None


def took(told, since, transcript="", start=0):
    """Whether an agent has the notes file in its conversation yet: the woken one's transcript past where it was,
    or for a new agent, any Claude or Codex transcript written since the press."""
    if transcript:
        return holds(transcript, told, start)
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    for f in [*claude.glob("*/*.jsonl"), *codex.glob("*/*/*/*.jsonl")]:
        try:
            st = f.stat()
        except OSError:
            continue
        if st.st_mtime >= since - 1 and st.st_size < MOST_NEW and holds(f, told):
            return True
    return False


def route(page, state, window_open=True):
    """What a press of send will do, from what Terminal Delight last said of the page's agent.
    send: into its prompt, as ever. wake: Terminal Delight wakes it. reopen: its conversation opens again.
    new: a new agent is told the page and the notes."""
    said = (state or {}).get("state")
    if said == "asleep":
        return {"how": "wake"}
    in_delight = bool(page.get("window") and page.get("session"))
    gone = said == "gone" or (in_delight and not window_open) or not (in_delight or page.get("seat") or alive(page))
    if not gone:
        return {"how": "send"}
    found = conversation(page)
    if found:
        return {"how": "reopen", "agent": page["agent"], "cwd": found["cwd"]}
    return {"how": "send"} if alive(page) else {"how": "new"}
