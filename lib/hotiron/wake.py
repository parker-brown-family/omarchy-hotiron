"""Where a page's notes go when the agent that made it has no pane to type them into.

A Claude or Codex conversation keeps its transcript after its terminal closes, and `omarchy-agent --session`
opens it again. So an agent whose pane is gone is woken in its own conversation, in the folder it worked in.
One that is still open where Hotiron can't type is left as it is, and a new agent starts from a copy of its
conversation. Only a page with no conversation goes to a new agent that knows nothing of it. The send button says
which before the press."""
import glob, json, mmap, os, re, time
from pathlib import Path
from urllib.parse import unquote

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


def claims(session):
    """Claude writes down which conversation each of its programs has open."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    for f in (home / "sessions").glob("*.json"):
        try:
            d = json.loads(f.read_text())
            if d["sessionId"] == session and store.started(int(d["pid"])) == str(d["procStart"]):
                return True
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return False


def running(session):
    """This conversation is open somewhere: a program was started with its id, or Claude says it has it open."""
    if claims(session):
        return True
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
    so it is not opened a second time, which would have two programs writing one transcript: a copy of it is."""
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


def has(w, made):
    """Whether the agent a send was opened for has the notes in its conversation. `w` is what the send wrote down of it
    (Desk.reopen), `made` when it went. For one started as a copy, the answer is the copy's own transcript."""
    if w.get("copy"):
        return copied(w["told"], made, w["transcript"])
    return w.get("watch", True) and took(w["told"], made, w.get("transcript") or "", int(w.get("start") or 0))


def reader(w, agent):
    """The agent a send was opened for, as a label names it."""
    return "a new agent" if w.get("copy") or not w.get("transcript") else f"{agent or 'the agent'}, woken"


def copied(told, since, transcript):
    """The conversation that began as a copy of this one and was told to read the notes file, or None while there is none."""
    f = Path(transcript)
    beside = f.parent.glob("*.jsonl") if not f.name.startswith("rollout-") else f.parents[3].glob("*/*/*/*.jsonl")
    for other in beside:
        try:
            if other != f and other.stat().st_mtime >= since - 1 and asked(other, told):
                return str(other)
        except OSError:
            continue
    return None


LOOK_BACK = 3 * 86400  # seconds
WRITES, SHOWS = {"Write": "file_path", "Edit": "file_path"}, {"declare_deliverable": "href", "open_document": "path"}


def names_page(e, path):
    """In this line of a transcript, the agent wrote this page, or showed it to the person, with a tool of its own.
    Reading it, or a page's words turning up in what a tool answered, is not that."""
    if e.get("type") == "assistant":  # Claude
        for c in (e.get("message") or {}).get("content") or []:
            if isinstance(c, dict) and c.get("type") == "tool_use" and isinstance(c.get("input"), dict):
                name = str(c.get("name"))
                key = WRITES.get(name) or next((k for t, k in SHOWS.items() if name.split("__")[-1] == t), None)
                if key and unquote(str(c["input"].get(key, "")).removeprefix("file://")) == path:
                    return True
    p = e.get("payload")
    if e.get("type") == "response_item" and isinstance(p, dict) and p.get("type") in ("function_call", "custom_tool_call"):  # Codex
        said = f"{p.get('name')} {p.get('arguments') or p.get('input') or ''}"
        return any(t in said for t in SHOWS) and bool(re.search(r"(?<![\w/.-])(file://)?" + re.escape(path) + r"(?![\w/.-])", said))
    return False


def says(f, word):
    """Whether these bytes are anywhere in a file. Read a piece at a time, so the rest of the program goes on meanwhile:
    one look over a whole transcript at once held the window's every answer for two seconds."""
    with open(f, "rb") as h:
        end = b""
        while piece := h.read(1 << 20):
            if word in end + piece:
                return True
            end = piece[-len(word):]
    return False


def maker(path, since):
    """The conversation that last wrote this page or showed it to the person: {"agent", "session"}, or {} when none did.
    A page that was only opened, by a click or a link, came with no agent, and this finds the one its notes are for.
    Only conversations written to after `since` are read. For a page older than LOOK_BACK none are: that would be weeks
    of every agent's work, gigabytes of it, for one click."""
    if since < time.time() - LOOK_BACK:
        return {}
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    codex = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    best, word = ("", {}), json.dumps(path, ensure_ascii=False)[1:-1].encode()
    for agent, files in (("Claude", claude.glob("*/*.jsonl")), ("Codex", codex.glob("*/*/*/rollout-*.jsonl"))):
        for f in files:
            session = UUID.search(f.stem[-36:])
            try:
                if not session or f.stat().st_mtime < since or not says(f, word):
                    continue
                with open(f, "rb") as h, mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ) as m:
                    at = m.rfind(word)
                    while at >= 0:  # from the end: the last one is the one that counts
                        begin, end = m.rfind(b"\n", 0, at) + 1, m.find(b"\n", at)
                        try:
                            e = json.loads(m[begin:end if end >= 0 else len(m)])
                            if names_page(e, path):
                                best = max(best, (str(e.get("timestamp") or ""), {"agent": agent, "session": session[0]}), key=lambda b: b[0])
                                break
                        except (ValueError, AttributeError, TypeError):
                            pass
                        at = m.rfind(word, 0, begin)
            except (OSError, ValueError):  # gone while looking, or empty
                continue
    return best[1]


def route(page, state, window_open=True, listening=False):
    """What a press of send will do, from what Terminal Delight last said of the page's agent.
    send: into its prompt, as ever. wake: Terminal Delight wakes it. reopen: its conversation opens again.
    copy: it is open where Hotiron can't type, so a new agent starts from a copy of its conversation.
    new: a new agent is told the page and the notes."""
    if listening:
        return {"how": "send"}
    said = (state or {}).get("state")
    if said == "asleep":
        return {"how": "wake"}
    in_delight = bool(page.get("window") and page.get("session"))
    gone = said in ("gone", "off") or (in_delight and not window_open) or not (in_delight or page.get("seat") or alive(page))
    if not gone:
        return {"how": "send"}
    found = conversation(page)
    if found:
        return {"how": "copy" if found["running"] else "reopen", "agent": page["agent"], "cwd": found["cwd"]}
    return {"how": "new"}
