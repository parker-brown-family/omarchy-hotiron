"""The turn-end check: a page an agent made for the person is on their stack before the agent's turn ends.

`hotiron setup --check` puts it in the settings of each agent program found here, which then runs `hotiron turn` as a
turn ends and gives it what it knows of that turn. The check reads the turn's own tool calls and its last message, looks
at the stack without writing to it, and when a page is missing sends the agent back once with the command to run. It
never does so twice in a row, and it says nothing at all when Hotiron isn't set up or anything goes wrong in here."""
import json, os, re, shutil, sqlite3, sys, time
from pathlib import Path
from urllib.parse import unquote

from . import pages
from .wake import SHOWS

PAGE = r"\.(?:html?|md)"
LINK = re.compile(r"file://(?:localhost)?(/[^\s<>()\"'`|\]]+?\.html?)(?=$|[\s<>()\"'`|\],.;:#?!*])", re.I)  # in a message
CALL = re.compile(r"[\"'`](?:file://)?(/[^\"'`\n]+?" + PAGE + r")[\"'`]", re.I)  # in the code of a Codex call
UNSAID = 1800  # seconds back a linked page may have been written, when the program doesn't say when its turn began


# ---- one turn, read ----
def moment(e):
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(e.get("timestamp")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def begins(e):
    """This line of a transcript is where a turn starts: the person's words to Claude, or Codex saying so."""
    if e.get("type") == "user" and not e.get("isMeta"):
        c = (e.get("message") or e).get("content")
        return isinstance(c, str) or isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "text" for b in c)
    return e.get("type") == "event_msg" and (e.get("payload") or {}).get("type") == "task_started"


def shown(e):
    """The pages this line of a transcript puts in front of the person, with one of Terminal Delight's tools."""
    if e.get("type") == "assistant":
        for b in (e.get("message") or {}).get("content") or []:
            key = isinstance(b, dict) and b.get("type") == "tool_use" and SHOWS.get(str(b.get("name")).split("__")[-1])
            path = unquote(str((b.get("input") or {}).get(key, "")).removeprefix("file://")) if key else ""
            if path.startswith("/") and re.search(PAGE + "$", path, re.I):
                yield path
    p = e.get("payload") or {}
    if e.get("type") == "response_item" and p.get("type") in ("function_call", "custom_tool_call"):
        said = f"{p.get('name')} {p.get('arguments') or p.get('input') or ''}"
        if any(t in said for t in SHOWS):
            yield from (unquote(path) for path in CALL.findall(said.replace('\\"', '"')))


def made(event):
    """The pages this turn made for the person: what it showed them, and HTML it wrote and only linked to."""
    began, named = None, []
    transcript = event.get("transcript_path")
    if transcript and os.path.exists(transcript):
        with open(transcript, errors="ignore") as lines:
            for line in lines:
                try:
                    e = json.loads(line)
                    if not isinstance(e, dict):
                        continue
                    if begins(e):
                        began, named = moment(e), []
                    named += shown(e)
                except (ValueError, AttributeError, TypeError):
                    pass
    since = began if began is not None else time.time() - UNSAID
    said = str(event.get("last_assistant_message") or event.get("prompt_response") or "")
    # A link to a page that was there before the turn is a pointer, not something this turn made.
    named += [p for p in map(unquote, LINK.findall(said)) if os.path.isfile(p) and os.stat(p).st_mtime >= since]
    return list(dict.fromkeys(os.path.realpath(p) for p in named if os.path.isfile(p)))


def missing(named, db):
    """Those no agent handed over. One that is there only because somebody opened the file counts as missing."""
    con = sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True, timeout=5)
    try:
        held = {os.path.realpath(r[0]) for r in con.execute("select path from pages where agent<>'' or session<>''")}
    finally:
        con.close()
    return [p for p in named if p not in held]


def turn(event):
    """What to tell the agent program, or None to let the turn end."""
    import shlex
    db = pages.state_home() / "stack.db"
    if event.get("stop_hook_active") or not db.exists():
        return None
    left = missing(made(event), db)
    if not left:
        return None
    runs = "\n".join(f'  hotiron add {shlex.quote(p)} --ask "what you need from them" --wait' for p in left)
    why = ("You made a page for the person this turn and it is not in Hotiron, so they won't find it on their stack. Run, in the "
           f"background:\n{runs}\nLeave --ask off if you need nothing, and add --follows OLD.html when the page answers their notes "
           "on an older one. If a page isn't for them to read, leave it out. Then end your turn, saying the page is in Hotiron.")
    return {"decision": "deny" if event.get("hook_event_name") == "AfterAgent" else "block", "reason": why}


def main():
    try:
        got = turn(json.load(sys.stdin))
        if got:
            print(json.dumps(got))
    except Exception:
        pass  # a broken check never traps an agent
    return 0


# ---- put in place ----
def hosts():
    """(agent program, its settings file, the event that ends a turn, ten seconds as it counts them) for each one here."""
    home = Path.home()
    claude, codex = Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude"), Path(os.environ.get("CODEX_HOME") or home / ".codex")
    every = (("Claude Code", claude / "settings.json", "Stop", 10), ("Codex", codex / "hooks.json", "Stop", 10), ("Gemini", home / ".gemini/settings.json", "AfterAgent", 10000))
    return [h for h in every if h[1].parent.is_dir()]


def ours(command):
    return re.search(r"hotiron['\"]? turn\b", str(command)) is not None


def read(file):
    """A settings file as it is, {} when there is none. One that can't be read as JSON raises, and is left alone."""
    got = json.loads(file.read_text()) if file.exists() and file.read_text().strip() else {}
    if not isinstance(got, dict) or not isinstance(got.get("hooks", {}), dict):
        raise ValueError("it isn't laid out as its program writes it")
    return got


def there(settings, event):
    """The commands that already run at a turn's end and have to do with Hotiron."""
    return [h.get("command", "") for g in settings.get("hooks", {}).get(event) or [] if isinstance(g, dict)
            for h in g.get("hooks") or [] if isinstance(h, dict) and "hotiron" in str(h.get("command"))]


def write(file, settings, kept):
    """Whole or not at all, through a link to the file it names, with the file as it was kept first."""
    file = Path(os.path.realpath(file))
    if file.exists():
        kept.mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.copy2(file, kept / f"{file.parent.name.lstrip('.')}-{file.name}.{time.strftime('%Y%m%d-%H%M%S')}")
    part = file.with_name(file.name + ".hotiron-part")
    part.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    if file.exists():
        shutil.copymode(file, part)
    os.replace(part, file)


def setup(put=False, undo=False, command=None, kept=None):
    """A line for each agent program: whether its turns are checked, after adding or taking out ours if asked to."""
    command = command or Path.home() / ".local/bin/hotiron"
    for name, file, event, ten in hosts():
        try:
            settings = read(file); has = there(settings, event)
            if undo and any(map(ours, has)):
                groups = [{**g, "hooks": [h for h in g.get("hooks") or [] if not ours(h.get("command"))]} for g in settings["hooks"][event]]
                settings["hooks"][event] = [g for g in groups if g["hooks"]]
                if not settings["hooks"][event]:
                    del settings["hooks"][event]
                write(file, settings, kept or pages.state_home() / "settings-before")
                said = "taken out"
            elif undo:
                said = "not there"
            elif has:
                said = "on" if any(map(ours, has)) else f"on, by a check of your own: {has[0]}"
            elif put:
                run = {"type": "command", "command": f"[ -x '{command}' ] && '{command}' turn; true", "timeout": ten}
                settings.setdefault("hooks", {}).setdefault(event, []).append({"hooks": [run]})
                write(file, settings, kept or pages.state_home() / "settings-before")
                said = "added" + (". Codex asks you to look it over before it runs: open Codex and say yes" if name == "Codex" else ", from its next session")
            else:
                said = "off. To have a page an agent forgets to hand over caught as its turn ends: hotiron setup --check"
        except (OSError, ValueError) as e:
            said = f"left alone, {file} can't be read: {e}"
        yield f"{name:<16} turn-end check {said}"
