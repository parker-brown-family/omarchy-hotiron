"""Where an agent lives, and how a person's words get into its prompt.

An agent that left `--wait` running is woken by that. Any other is reached through
the program it runs in: Terminal Delight, Herdr, T3 Code or tmux. Each answers
delivered, waiting, refused or unknown, and nothing here calls a thing delivered
that the program on the other side did not."""
import json, os, re, shutil, socket, subprocess, time
from pathlib import Path


def seat(env=os.environ):
    """Which of those programs this agent runs in, from its own environment."""
    got = {}
    if env.get("HERDR_PANE_ID"):
        got["herdr"] = {"pane": env["HERDR_PANE_ID"], "socket": env.get("HERDR_SOCKET_PATH", "")}
    if env.get("T3CODE_THREAD_ID"):
        got["t3"] = {"thread": env["T3CODE_THREAD_ID"]}
    if env.get("TMUX") and env.get("TMUX_PANE"):
        got["tmux"] = {"pane": env["TMUX_PANE"], "socket": env["TMUX"].split(",")[0]}
    return got


def run(argv, text=None, env=None, seconds=20):
    try:
        r = subprocess.run(argv, input=text, capture_output=True, text=True, timeout=seconds, env={**os.environ, **(env or {})})
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except subprocess.TimeoutExpired:
        return None, "", "no answer in time"
    except OSError as e:
        return 127, "", str(e)


def answer(state, why="", code=""):
    return {"state": state, "why": why, "code": code}


# ---- Terminal Delight: one line to the window that holds the agent, one line back ----
def line(sock, words, seconds=15):
    with socket.socket(socket.AF_UNIX) as c:
        c.settimeout(seconds)
        c.connect(str(sock))
        c.sendall(words.encode() + b"\n")
        return c.makefile(encoding="utf-8").readline().strip()


def delight(window):
    """(socket, pid) of the Terminal Delight window with this session key, or None."""
    home = Path(os.environ.get("XDG_RUNTIME_DIR") or "/nowhere") / "terminal-delight"
    for sock in home.glob("ctl-*.sock"):
        try:
            said = line(sock, "whoami", 2).split()
        except OSError:
            continue
        if len(said) >= 3 and said[0] == "ok" and said[1] == window:
            return sock, int(said[2])
    return None


WHY = {"reader_off": "Notes from Hotiron is switched off in Terminal Delight: Settings, Sharing & access",
       "not_the_reader": "Terminal Delight only takes notes from a Hotiron the Omarchy shell started. Close this window and open it from the bar",
       "gone": "the agent is no longer open in Terminal Delight", "other_conversation": "that pane holds another conversation now",
       "read_only": "that pane is marked read-only", "off_limits": "that pane is off limits"}


def ask_delight(page, verb, **more):
    if not (page["window"] and page["session"]):
        return None
    at = delight(page["window"])
    if not at:
        return answer("refused", "that Terminal Delight window is closed", "gone")
    ask = {"window": page["window"], "agent": page["session"], **more}
    if page["pane"].isdigit() and verb == "deliver":
        ask["pane"] = int(page["pane"])
    try:
        said = line(at[0], f"{verb} {json.dumps(ask, ensure_ascii=False)}")
    except OSError as e:
        return answer("unknown", f"Terminal Delight didn't answer: {e}")
    if not said:
        return answer("unknown", "Terminal Delight closed the line before it answered")
    try:
        got = json.loads(said)
        state = str(got["state"])
        if verb == "deliver" and state not in ("delivered", "waiting", "refused", "unknown"):
            # A newer Terminal Delight saying something this Hotiron can't read: kept for the agent, never queued for ever.
            return answer("refused", f"Terminal Delight answered \"{state[:40]}\", which this Hotiron doesn't know", "unknown_state")
        return answer(state, WHY.get(got.get("code"), str(got.get("why") or "")), str(got.get("code") or ""))
    except (ValueError, KeyError, TypeError):
        if said.startswith("{"):
            return answer("unknown", "Terminal Delight's answer was cut short")
        # A window from before it had this door answers in plain words.
        return answer("refused", "this Terminal Delight is too old to take notes in its prompt", "old")


# ---- what the agent that made a page is doing, for its card ----
WORDS = {"state": str, "since_ms": int, "started_ms": int, "last_call_ms": int, "program": str, "model": str, "effort": str, "tokens": int, "tool": str}
FOUND = {}  # window -> (socket, when it was found): whoami is asked of every window, so not every few seconds


def where(window, fresh=30):
    at = FOUND.get(window)
    if at and time.time() - at[1] < fresh:
        return at[0]
    got = delight(window)
    FOUND[window] = (got[0] if got else None, time.time())
    return FOUND[window][0]


def agent_state(page):
    """What Terminal Delight says the agent that made this page is doing, or None when it can't say:
    no window of its own, a Terminal Delight too old to answer, or no answer in time. With Notes from Hotiron
    switched off it is {"state": "off"}, so the card can say why it knows nothing rather than look empty. Only what it sent is kept, and a value it did not know stays out: nothing here is made up."""
    if not (page.get("window") and page.get("session")):
        return None
    sock = where(page["window"])
    if not sock:
        return None
    ask = {"window": page["window"], "agent": page["session"]}
    if str(page.get("pane") or "").isdigit():
        ask["pane"] = int(page["pane"])
    try:
        got = json.loads(line(sock, "agent-state " + json.dumps(ask, ensure_ascii=False), 2))
    except OSError:
        FOUND.pop(page["window"], None)  # a window that has closed, or another on that socket now
        return None
    except ValueError:
        return None  # an older window answers in plain words
    if isinstance(got, dict) and got.get("state") == "refused" and got.get("code") == "reader_off":
        return {"state": "off"}  # the person keeps Terminal Delight's agents from Hotiron: the card says so, and where to change it
    agent = got.get("agent") if isinstance(got, dict) and got.get("state") == "read" else None
    if not isinstance(agent, dict) or not isinstance(agent.get("state"), str):
        return None
    return {k: v for k, v in agent.items() if k in WORDS and isinstance(v, WORDS[k]) and not isinstance(v, bool) and (k == "state" or v != "")}


def holding(session):
    """The Terminal Delight window this conversation is open or asleep in, by its session key, or ""."""
    home = Path(os.environ.get("XDG_RUNTIME_DIR") or "/nowhere") / "terminal-delight"
    for sock in home.glob("ctl-*.sock"):
        try:
            said = line(sock, "whoami", 2).split()
        except OSError:
            continue
        if len(said) >= 3 and said[0] == "ok" and (agent_state({"window": said[1], "session": session}) or {}).get("state") not in (None, "off", "gone"):
            return said[1]
    return ""


# ---- the others ----
def herdr(seat, *words):
    return run(["herdr", *words], env={"HERDR_SOCKET_PATH": seat["socket"]} if seat["socket"] else {})


def tmux(seat, *words, text=None):
    return run(["tmux", "-S", seat["socket"], *words], text)


def deliver(page, key, text):
    """Put the words in front of the agent that made this page. The same key never goes in twice."""
    got = ask_delight(page, "deliver", key=key, text=text)
    if got:
        return got
    at = json.loads(page["seat"] or "{}")
    if "herdr" in at:
        code, out, err = herdr(at["herdr"], "agent", "prompt", at["herdr"]["pane"], text)
        blocked = "agent_blocked" in out + err
        return answer("delivered") if code == 0 else answer("unknown", "Herdr gave no answer in time") if code is None else answer("refused", "the agent is waiting for an answer in Herdr" if blocked else f"Herdr said: {err or out}"[:200])
    if "t3" in at:
        code, out, err = run(["t3", "thread", "send", at["t3"]["thread"], "-"], text, seconds=40)
        return answer("delivered") if code == 0 else answer("unknown", "T3 Code gave no answer in time") if code is None else answer("refused", f"T3 Code said: {err or out}"[:200])
    if "tmux" in at:
        return answer(*into_tmux(at["tmux"], text, page))
    return answer("refused", "", "nowhere")


def in_front(page, tty):
    """Is this page's own agent the program that a key typed at this terminal would reach?"""
    if not page["pid"] or not started_then(page):
        return False
    try:
        f = Path(f"/proc/{page['pid']}/stat").read_text().rsplit(")", 1)[1].split()
        dev, its = os.stat(tty).st_rdev, int(f[4])
    except (OSError, IndexError, ValueError):
        return False
    return f[2] == f[5] and (os.major(dev), os.minor(dev)) == (its >> 8 & 0xfff, its & 0xff | its >> 12 & 0xfff00)


def into_tmux(at, text, page):
    """tmux can't say what its pane is showing, and Enter on a permission question would answer it. So the words go in and the person presses Enter."""
    code, out, _ = tmux(at, "display-message", "-p", "-t", at["pane"], "#{pane_tty} #{pane_in_mode} #{bracket_paste_flag}")
    pane = out.split()
    if code != 0 or len(pane) < 2:
        return "refused", "its tmux pane is closed"
    if not in_front(page, pane[0]):
        return "refused", "something other than the agent is in its tmux pane"
    if pane[2:] != ["1"]:  # it takes a paste as typing, so the first line's end would be Enter; an older tmux can't say
        return "refused", "its tmux pane would take each line of a paste as Enter"
    if pane[1] != "0":
        tmux(at, "send-keys", "-t", at["pane"], "-X", "cancel")
    if tmux(at, "load-buffer", "-b", "hotiron", "-", text=text)[0] != 0 or tmux(at, "paste-buffer", "-p", "-d", "-b", "hotiron", "-t", at["pane"])[0] != 0:
        return "refused", "tmux didn't take the words"
    return "delivered", "they are in its prompt, and Enter there sends them"


# ---- going to the agent ----
def windows():
    code, out, _ = run(["hyprctl", "clients", "-j"], seconds=3)
    try:
        return {c["pid"]: c for c in json.loads(out)} if code == 0 else {}
    except (ValueError, KeyError, TypeError):
        return {}


def focus(pid):
    for words in (f'hl.dsp.focus({{ window = "pid:{pid}" }})',), ("focuswindow", f"pid:{pid}"):
        if run(["hyprctl", "dispatch", *words], seconds=3)[1] == "ok":
            return True
    return False


def holder(pid, shown):
    """The window a program is drawn in: its own, or the terminal above it."""
    while pid and pid > 1 and pid not in shown:
        try:
            pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            return None
    return pid if pid in shown else None


def named(name):
    for p in Path("/proc").iterdir():
        try:
            if p.name.isdigit() and (p / "comm").read_text().strip() == name:
                yield int(p.name)
        except OSError:
            pass


def go(page):
    """Bring the agent's own window and pane to the front. Says what happened."""
    if page["window"] and (at := delight(page["window"])):
        got = ask_delight(page, "show-agent")
        raised = focus(at[1])
        if got is None:  # an agent Terminal Delight can't name (no session id): its window comes forward, not its tab
            return raised, "" if raised else "Terminal Delight is open, but it can't say which tab this agent is in"
        if got["state"] == "shown":
            return True, ""
        return raised, got["why"] if got["code"] != "old" else "Terminal Delight is in front, but this version can't turn to the agent's tab"
    at, shown = json.loads(page["seat"] or "{}"), windows()
    if "herdr" in at:
        herdr(at["herdr"], "agent", "focus", at["herdr"]["pane"])
        pids = named("herdr")
    elif "tmux" in at:
        for what in "select-window", "select-pane":
            tmux(at["tmux"], what, "-t", at["tmux"]["pane"])
        pids = map(int, tmux(at["tmux"], "list-clients", "-F", "#{client_pid}")[1].split())
    elif "t3" in at:
        pids = (p for p, c in shown.items() if re.search(r"t3", c.get("class", ""), re.I))
    else:
        pids = [page["pid"]] if page["pid"] and started_then(page) else []
    for pid in pids:
        if (w := holder(pid, shown)) and focus(w):
            return True, ""
    return False, "its window is closed"


def started_then(page):
    from .store import started
    return started(page["pid"]) == page["pid_started"]
