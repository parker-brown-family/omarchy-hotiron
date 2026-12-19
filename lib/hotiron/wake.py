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


FIRST = 64 << 10  # a new agent's first message is in the first bytes of its transcript
MADE = {}  # (transcript, page path) -> the size at which it was found not to name the page, or True once it does


def holds(f, words, start=0, end=None):
    """Whether the file holds these words, from `start` on, and before `end` when it is given."""
    try:
        with open(f, "rb") as h:
            if os.fstat(h.fileno()).st_size <= start:
                return False
            with mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ) as m:
                return m.find(words.encode(), max(0, start - len(words.encode())), end if end is not None else len(m)) >= 0
    except (OSError, ValueError):
        return False


def made(transcript, path):
    """The conversation's transcript names the page: it is the one that made it. A transcript only grows, so a yes is
    kept, and a no is asked again only once the file has grown."""
    key = (str(transcript), path)
    was = MADE.get(key)
    if was is True:
        return True
    try:
        size = os.path.getsize(transcript)
    except OSError:
        return False
    if was == size:
        return False
    MADE[key] = True if holds(transcript, path, max(0, (was or 0) - len(path.encode()))) else size
    return MADE[key] is True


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
    """The conversation that made this page: {"agent", "session", "cwd", "transcript", "running"}, else None.
    It must be the one that made the page (its transcript names the page). `running` says it is open somewhere,
    so it is not woken a second time: its notes are kept for it."""
    agent, session = HARNESS.get(page.get("agent") or ""), page.get("session") or ""
    if not agent or not UUID.fullmatch(session):
        return None
    found = transcript(agent, session)
    if not found or not made(found[0], page.get("path") or "\0"):
        return None
    cwd = folder_in(*found)
    if not (cwd and os.path.isdir(cwd)):
        return None
    return {"agent": agent, "session": session, "cwd": cwd, "transcript": str(found[0]), "running": alive(page) or running(session)}


def prompted(e, told):
    """This transcript line is a message typed to the agent that names the notes file, not a tool's output that mentions it.
    Claude marks tool results as the user's too, so only text counts; Codex keeps tool output out of the user's role."""
    if not isinstance(e, dict):
        return False
    if e.get("type") == "user":  # Claude
        c = (e.get("message") or {}).get("content")
        texts = [c] if isinstance(c, str) else [i.get("text") for i in c if isinstance(i, dict) and i.get("type") == "text"] if isinstance(c, list) else []
    elif e.get("type") == "response_item" and isinstance(e.get("payload"), dict) and e["payload"].get("role") == "user":  # Codex
        c = e["payload"].get("content")
        texts = [i.get("text") for i in c if isinstance(i, dict) and i.get("type") == "input_text"] if isinstance(c, list) else []
    else:
        return False
    return any(isinstance(t, str) and told in t for t in texts)


def asked(f, told, start=0, end=None):
    """The notes file was named to the agent in this transcript, from `start` on (and before `end`)."""
    word = told.encode()
    try:
        with open(f, "rb") as h:
            if os.fstat(h.fileno()).st_size <= start:
                return False
            with mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ) as m:
                stop = min(end if end is not None else len(m), len(m))
                at = m.find(word, start, stop)
                while at >= 0:
                    first, last = m.rfind(b"\n", 0, at) + 1, m.find(b"\n", at)
                    try:
                        if prompted(json.loads(m[first:last if last >= 0 else len(m)]), told):
                            return True
                    except ValueError:
                        pass
                    at = m.find(word, (last if last >= 0 else len(m)), stop)
    except (OSError, ValueError):
        pass
    return False


def took(told, since, transcript="", start=0):
    """Whether an agent has the notes file in its conversation yet: the woken one's transcript past where it was,
    or for a new agent, a Claude or Codex transcript written since the press whose first message names it."""
    if transcript:
        return asked(transcript, told, start)
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    for f in [*claude.glob("*/*.jsonl"), *codex.glob("*/*/*/*.jsonl")]:
        try:
            st = f.stat()
        except OSError:
            continue
        if st.st_mtime >= since - 1 and asked(f, told, 0, FIRST):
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
    if found and found["running"]:
        return {"how": "elsewhere", "agent": page["agent"]}
    if found:
        return {"how": "reopen", "agent": page["agent"], "cwd": found["cwd"]}
    return {"how": "send"} if alive(page) else {"how": "new"}
