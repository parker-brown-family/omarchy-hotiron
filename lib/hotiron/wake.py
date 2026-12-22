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


FIRST = 64 << 10  # as much of a conversation's first message as is kept: the one Hotiron types is far shorter
CODEX_OWN = ("# AGENTS.md instructions", "<environment_context>", "<user_instructions>")  # Codex writes these as the person's
OPENED = {}  # transcript -> (how far it was read, its first typed message or None while there is none yet)
MADE = {}  # (transcript, page path) -> the size at which it was found not to name the page, or True once it does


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


def typed(e):
    """The message typed to the agent in this transcript line, or None when the line is anything else.
    Claude marks tool results as the user's too, so only text counts, and marks what it adds itself as meta. Codex keeps
    tool output out of the user's role, but writes its instructions and the folder it is in there, ahead of the first prompt."""
    if not isinstance(e, dict):
        return None
    if e.get("type") == "user" and not e.get("isMeta") and not e.get("isCompactSummary"):  # Claude
        c, kind = (e.get("message") or {}).get("content"), "text"
    elif e.get("type") == "response_item" and isinstance(e.get("payload"), dict) and e["payload"].get("role") == "user":  # Codex
        c, kind = e["payload"].get("content"), "input_text"
    else:
        return None
    texts = [c] if isinstance(c, str) else [i.get("text") for i in c if isinstance(i, dict) and i.get("type") == kind] if isinstance(c, list) else []
    texts = [t for t in texts if isinstance(t, str) and not (kind == "input_text" and t.lstrip().startswith(CODEX_OWN))]
    return "\n".join(texts) if texts else None


def first(f):
    """The first message typed in this conversation, or None while there is none, however much its program wrote before it.
    It never changes once written, so it is kept, and until then only what was added since the last look is read."""
    at, text = OPENED.get(str(f), (0, None))
    if text is not None:
        return text
    try:
        with open(f, "rb") as h:
            h.seek(at if at <= os.fstat(h.fileno()).st_size else 0)
            at = h.tell()
            for line in h:
                if not line.endswith(b"\n"):
                    break  # still being written
                at += len(line)
                if b'"user"' not in line:
                    continue
                try:
                    text = typed(json.loads(line))
                except (ValueError, AttributeError):
                    continue
                if text is not None:
                    text = text[:FIRST]
                    break
    except OSError:
        return None
    OPENED[str(f)] = (at, text)
    return text


def asked(f, told, start=0):
    """The agent was told to read the notes file in this transcript, from `start` on, in the words agent.py types.
    A message that only mentions the file, such as a question about it, hands nobody the notes."""
    word, order = told.encode(), re.compile(r"\b[Rr]ead " + re.escape(told) + r"([:.]|\s*$)")
    try:
        with open(f, "rb") as h:
            if os.fstat(h.fileno()).st_size <= start:
                return False
            with mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ) as m:
                at = m.find(word, start)
                while at >= 0:
                    begin, end = m.rfind(b"\n", 0, at) + 1, m.find(b"\n", at)
                    end = end if end >= 0 else len(m)
                    try:
                        if order.search(typed(json.loads(m[begin:end])) or ""):
                            return True
                    except (ValueError, AttributeError):
                        pass
                    at = m.find(word, end)
    except (OSError, ValueError):
        pass
    return False


def took(told, since, transcript="", start=0):
    """Whether an agent has the notes file in its conversation yet: the woken one was told to read it past where its
    transcript was, or a new agent's conversation, written to since the press, opens with a message that names it."""
    if transcript:
        return asked(transcript, told, start)
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    for f in [*claude.glob("*/*.jsonl"), *codex.glob("*/*/*/*.jsonl")]:
        try:
            st = f.stat()
        except OSError:
            continue
        if st.st_mtime >= since - 1 and told in (first(f) or ""):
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
