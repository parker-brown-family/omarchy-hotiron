"""The program behind the window: one per person, alive while the window is.

It serves the window its list and takes what you do there, saves notes into the
files, and hands your answers to the agents. It listens on 127.0.0.1 only. The
window's address holds a secret no page is told; a page's own address can show
what serve.py allows and save that page's own notes, nothing else."""
import base64, contextlib, fcntl, hashlib, hmac, itertools, json, os, re, secrets, shutil, signal, socket, subprocess, sys, threading, time, tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

from . import agent, apps, doors, hands, home, links, pages, serve, wake
from .store import LOOK_LATE, PILES, Store, repository, short_title, when


def woke(via):
    """What a send that woke an agent wrote down: the notes file, and the transcript and where in it to look. Else None."""
    try:
        w = json.loads(via or "")
    except ValueError:
        return None
    return w if isinstance(w, dict) and w.get("told") else None


def maybe(via):
    """A kept send the agent may have had all the same: one whose door said nothing, or one a woken agent never read."""
    return via == "unsure" or via.startswith("unsure:") or bool(woke(via))
WOKE_WAIT = 600  # seconds a woken or new agent is given to read the notes before they go back to being kept

ROOT = Path(__file__).resolve().parents[2]
# What the page engine writes, again and again, when the graphics card won't draw for it, and the page sits blank:
# a context it lost once the card's memory was full (issue 6), or one it could never make (on 2026-12-18 it fell back
# to Vulkan, failed to start Skia there, and said so 400,000 times in three minutes with most of the card free).
LOST = re.compile(rb"context lost via|context is marked as lost|context already lost"
                  rb"|Failed to initialize Skia for SharedContextState|SharedImageStub: unable to create context")
SOFT = "The graphics card wouldn't draw the page, so it is drawn without the card until Hotiron opens again. Your notes are as you left them"
BARE = "The graphics card had no memory left, so Hotiron is drawn without it until it opens again, and moves less smoothly. Your notes are as you left them"
BLANK = "The page in front draws nothing, with or without the graphics card. Your notes are saved in it. Close Hotiron and open it again; if the page stays blank, restart the computer"
FULL = "The graphics card is nearly full, so pages are drawn without it until Hotiron opens again"
CRASHED = "Hotiron's window crashed, so it was opened again. Your notes are as you left them"
CRASHES = tuple(-s for s in (signal.SIGSEGV, signal.SIGABRT, signal.SIGBUS, signal.SIGILL, signal.SIGFPE, signal.SIGTRAP))
ROOM = 1024  # MiB free on the card, under which the page engine doesn't start on it
MESA = Path("/usr/share/glvnd/egl_vendor.d/50_mesa.json")  # the drawing library that can work on the processor alone
MOST_LOG = 32 << 20  # window.log is emptied past this: an engine repeating itself would otherwise fill the disk
# The page engine reaches nothing but Hotiron. A page's own walls (serve.walls) don't govern WebRTC or a connection warmed
# up ahead of time, so everything goes to a proxy, and WebRTC may go only by the proxy. The proxy is Hotiron itself, which
# refuses all but an app the page's agent named (apps.py) and opens no tunnel. It is called out.localhost because the rule
# that no name resolves would catch 127.0.0.1 too. Chromium would let every address on this machine, and link-local ones on
# the network, skip a proxy; only Hotiron's own port may.
def shut(port):
    return f"--proxy-server=http://out.localhost:{port} --proxy-bypass-list=<-loopback>;127.0.0.1:{port};*.localhost:{port} --force-webrtc-ip-handling-policy=disable_non_proxied_udp --host-resolver-rules=\"MAP * ~NOTFOUND, EXCLUDE *.localhost\""


QML = next((q for q in ("/usr/lib/qt6/bin/qml", "/usr/lib64/qt6/bin/qml") if os.path.exists(q)), shutil.which("qml6") or "")
MOST_POST = 8 * 1048576
MOST_PICTURE = 40 * 1048576  # as a file; a third more on its way here


def runtime():
    d = Path(os.environ.get("XDG_RUNTIME_DIR") or pages.state_home()) / ("hotiron" + (f"-{hashlib.sha256(str(pages.apart()).encode()).hexdigest()[:8]}" if pages.apart() else ""))
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def nvidia(drm=Path("/sys/class/drm")):
    """Is the desktop drawn with an NVIDIA card? The desktop's own word for it, or, where that is missing, whether such a
    card has a screen on it: a window opened from a link (xdg-open) is not told what the desktop was, and blinked."""
    said = os.environ.get("__GLX_VENDOR_LIBRARY_NAME")
    if said:
        return said == "nvidia"
    for f in drm.glob("card*-*/status"):  # the kernel's own list, which wakes no card
        try:
            if f.read_text().strip() == "connected" and (f.parent / "device/device/driver").resolve().name == "nvidia":
                return True
        except OSError:
            pass
    return False


def steady():
    """Are pages drawn without the card from the start? On NVIDIA the page engine hands each new picture of a page over
    through Vulkan, and while another program keeps the card busy the page is missing until that picture is done: it
    blinked once a second on 2026-12-22, with 12 GB free and nothing in the log to see it by. `draw = "card"` goes back."""
    return nvidia() and word("draw") == "steady"


def room():
    """MiB free on the card the desktop is drawn with, or None when nothing here can say. Only NVIDIA's is asked, and only
    where the desktop uses it: asking a second card that sleeps would wake it."""
    if not nvidia() or not shutil.which("nvidia-smi"):
        return None
    free = re.findall(r"(?m)^\s*(\d+)\s*$", doors.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], seconds=3)[1] or "")
    return max(map(int, free)) if free else None


def config_file():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "hotiron/config.toml"


def config():
    try:
        return tomllib.loads(config_file().read_text())
    except (OSError, tomllib.TOMLDecodeError):
        return {}


# Settings that are one word at the top of config.toml, each with the words it may be. The first stands until one is picked.
# screen: which screen the window opens on while no place is kept.
# new_agent: what a send does when it can't go where its button said. "ask" shows the person where it would go instead
# and waits for their yes; "straight" goes there at once.
# links: a link to the web or the mail that the person pressed opens after a card has shown its address ("ask"), or at once
# ("straight") when the page's own file holds that address. One a script made up is always shown first.
# apps: a running app a page's agent named (apps.py) is in the page after the person's yes ("ask"), or at once ("straight").
# draw: "steady" draws pages without the card where the desktop uses an NVIDIA one; "card" draws them with it (steady()).
WORDS = {"screen": ("tall", "here"), "new_agent": ("ask", "straight"), "links": ("ask", "straight"), "apps": ("ask", "straight"), "draw": ("steady", "card")}


def word(key):
    to = config().get(key)
    return to if to in WORDS[key] else WORDS[key][0]


def set_word(key, to):
    """One of those settings, from the settings book. Only its one line of config.toml changes."""
    if to not in WORDS.get(key, ()):
        raise ValueError("There is no such setting")
    f = config_file().resolve()  # one kept elsewhere and linked here stays a link
    text = f.read_text() if f.exists() else ""
    line = f'{key} = "{to}"'
    # Only above the first [table]: the same word inside one is that table's own.
    top = re.search(r"(?m)^[ \t]*\[", text)
    head, rest = (text[:top.start()], text[top.start():]) if top else (text, "")
    have = re.compile(rf'(?m)^[ \t]*{key}[ \t]*=.*$')
    # A key put after a [table] would belong to that table, so a new one goes at the top.
    new = (have.sub(line, head, count=1) if have.search(head) else line + "\n" + head) + rest
    try:
        if tomllib.loads(new).get(key) != to:
            raise ValueError
    except (tomllib.TOMLDecodeError, ValueError):
        raise ValueError(f"{f} can't be read as settings, so it was left as it is")
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f".{f.name}.{os.getpid()}")
    tmp.write_text(new)
    os.replace(tmp, f)


def notes_said(n):
    return f"{n} note" + ("" if n == 1 else "s")


# The strike played when notes are sent, as workshopped in docs/plans/strike. Each key: (default, low, high), or for a word
# (default, every word allowed). The defaults were tuned by eye in the workshop's third round, and the hammer's again once it could be seen to swing. Pace is speed: 2 is twice as fast.
STRIKE_RANGES = {"on": (True,), "words": (True,), "clunks": (4, 1, 4), "strikes": (2, 1, 5), "swing": (1.0, 0.06, 2.0), "gap": (2.0, 0.2, 3.5),
                 "gone": (0.5, 0.15, 1.5), "rebuild": (1.95, 0.5, 2.5), "pace": (1.54, 0.5, 2.0), "tilt": (26, 0, 75), "shake": (2.0, 0, 2),
                 "sparks": (1.55, 0, 2), "flash": (1.8, 0, 2), "style": ("glitch", ("glitch", "glow")), "look": ("steel", ("steel", "plastic")), "hold": (2.25, 0.5, 3.0)}
STRIKE = {k: r[0] for k, r in STRIKE_RANGES.items()}


def strike_settings(conf):
    """[strike] from config.toml. A value of the wrong kind or out of range is dropped, and its default stands."""
    got, raw = dict(STRIKE), conf.get("strike")
    if not isinstance(raw, dict):
        return got
    for k, v in raw.items():
        r = STRIKE_RANGES.get(k)
        if r is None or isinstance(v, bool) != isinstance(r[0], bool):
            continue
        if isinstance(v, bool):
            got[k] = v
        elif isinstance(r[0], str):
            if v in r[1]:
                got[k] = v
        elif isinstance(v, (int, float)) and (isinstance(r[0], float) or float(v).is_integer()) and r[1] <= v <= r[2]:
            got[k] = type(r[0])(v)
    return got


def set_strike(key, to):
    """One setting of the strike, from the settings card. Only its one line in config.toml's [strike] changes, or is added."""
    r = STRIKE_RANGES.get(key)
    if r is None or isinstance(to, bool) != isinstance(r[0], bool) or strike_settings({"strike": {key: to}})[key] != to:
        raise ValueError("The strike has no such setting")
    to = round(float(to), 2) if isinstance(r[0], float) else type(r[0])(to)
    value = ("true" if to else "false") if isinstance(to, bool) else f'"{to}"' if isinstance(to, str) else repr(to)
    f = config_file().resolve()  # one kept elsewhere and linked here stays a link
    text = f.read_text() if f.exists() else ""
    line = f"{key} = {value}"
    head = re.search(r'(?m)^[ \t]*\[strike\][ \t]*(#.*)?$', text)
    if head:
        rest = re.search(r'(?m)^[ \t]*\[', text[head.end():])
        stop = head.end() + rest.start() if rest else len(text)
        body, have = text[head.end():stop], re.compile(rf'(?m)^[ \t]*{key}[ \t]*=.*$')
        body = have.sub(line, body, count=1) if have.search(body) else "\n" + line + body
        new = text[:head.end()] + body + text[stop:]
    else:
        new = text + ("\n" if text and not text.endswith("\n") else "") + ("\n" if text else "") + "[strike]\n" + line + "\n"
    try:
        if tomllib.loads(new).get("strike", {}).get(key) != to:
            raise ValueError
    except (tomllib.TOMLDecodeError, ValueError, AttributeError):
        raise ValueError(f"{f} can't be read as settings, so it was left as it is")
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f".{f.name}.{os.getpid()}")
    tmp.write_text(new)
    os.replace(tmp, f)


def ground():
    """The Omarchy wallpaper the strike shows behind the glass, when it is a picture."""
    home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    for f in (home / "omarchy/current/background", Path.home() / ".config/omarchy/current/background"):
        try:
            p = f.resolve(strict=True)
        except OSError:
            continue
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            return str(p)
    return None


def theme_file():
    home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    for f in (home / "omarchy/current/theme/colors.toml", Path.home() / ".config/omarchy/current/theme/colors.toml"):
        if f.exists():
            return f
    return None


def theme():
    t = {"mode": "dark", "background": "#14161c", "foreground": "#cdd1d8", "accent": "#dcb468", "green": "#8ba686", "red": "#d9636c"}
    f = theme_file()
    try:
        got = tomllib.loads(f.read_text()) if f else {}
        t.update({k: v for k, v in got.items() if isinstance(v, str) and (k == "mode" or re.fullmatch(r"#[0-9a-fA-F]{6}", v))})
    except (OSError, tomllib.TOMLDecodeError):
        pass
    return t


# Narrower than the walls every page gets (serve.walls), which keep its pictures from going past its own addresses.
MARKDOWN_MAY = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src http: https: data:; media-src http: https:; font-src 'self'"


class Desk:
    def __init__(self):
        self.store, self.lock = Store(), threading.RLock()
        self.news = threading.Condition()
        self.v = 1
        # A program's arguments can be read by every other program of yours. So the window is started with a
        # ticket that works once, for that process alone, and trades it for the address that can send.
        self.ui, self.ticket = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.docs = {}                       # page id -> what the open page was given
        self.wanted = None                   # a page to bring up: [serial, id]
        self.serial, self.changed = 0, {}    # page id -> rewritten since it was drawn
        self.gone = {}                       # page id -> keys of notes kept aside because their passage was rebuilt away
        self.child, self.seen, self.late = None, (), None
        self.sought = set()                  # pages with no agent whose maker has been looked for already
        self.blank = False                   # the window says the page in front draws nothing
        self.handing = set()                 # answers being handed over right now
        self.opening = set()                 # pages an agent is being opened for right now (0: a fresh one)
        self.asked = {}                      # a send waiting for a yes to going elsewhere -> what its card said
        self.opened = {}                     # page -> the Terminal Delight window its last send opened a tab in
        self.states = {}                     # (window, agent) -> (when, what Terminal Delight said): one ask for many cards
        self.http, self.key = self.listen()
        self.http.daemon_threads, self.http.desk = True, self
        self.origin = f"http://127.0.0.1:{self.http.server_port}"
        self.sites = serve.Sites(self.http.server_port)
        self.eye, self.fetched = hands.Eye(self.http.server_port), None   # bytes of the recogniser here so far, while it is being fetched
        self.said = None                     # where the dictation in progress will be written
        self.showing = None                  # the page the window last opened
        self.leave, self.soft = False, False # the window asked to close itself; the page engine drawing without the card
        self.bare = False                    # and the window itself drawing without it
        self.crashed = None                  # when the window last crashed and was opened again
        self.log_at, self.losses = 0, []     # how far window.log has been read; when the engine last said its context was lost

    def listen(self):
        """The same port and key as last time when possible: a page's half-written note is kept under its address."""
        f = self.store.home / "address.json"
        try:
            was = json.loads(f.read_text())
            port, key = int(was["port"]), bytes.fromhex(was["key"])
        except (OSError, ValueError, KeyError, TypeError):
            port, key = 0, secrets.token_bytes(32)
        try:
            http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OSError:
            http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        f.touch(mode=0o600)
        f.write_text(json.dumps({"port": http.server_port, "key": key.hex()}))
        return http, key

    # ---- telling the window ----
    def bump(self):
        with self.news:
            self.v += 1
            self.news.notify_all()
        self.store.tell_bar()

    def want(self, id, named=True):
        """Bring a page up. One nobody named is only an offer: it gives way to a note being written."""
        self.serial += 1
        self.wanted = [self.serial, id, named]
        self.bump()

    def pictured(self, rows):
        for r in rows:
            f = self.store.home / f"thumbs/{r['id']}.png"
            r["shot"] = f"{f.as_uri()}?{f.stat().st_mtime_ns}" if f.exists() else ""
        return rows

    def asks_delight(self, rows):
        """Which cards Terminal Delight can say something about (their agent kept its window and conversation), and the
        last thing it said, so a card drawn again starts where it was. Nothing is asked here."""
        known = {r[0]: (r[1], r[2]) for r in self.store.db.execute("select id,window,session from pages where window<>'' and session<>''")}
        for r in rows:
            r["delight"] = r["id"] in known
            r["agent_state"] = self.states.get(known.get(r["id"]), (0, None))[1]
            r["short"] = short_title(r["title"])  # what the card says; the bar over the page keeps the whole title
        return rows

    def agent(self, id):
        """What the agent that made this page is doing now, for its card. Asked at most every few seconds
        whatever the number of cards, and None whenever Terminal Delight can't say."""
        with self.lock:
            page = self.store.get(id)
        if not page or not (page["window"] and page["session"]):
            return None
        key = (page["window"], page["session"])
        was = self.states.get(key)
        if was and time.time() - was[0] < 4:
            return was[1]
        got = doors.agent_state(page)
        self.states[key] = (time.time(), got)
        return got

    def model(self):
        with self.lock:
            piles = {k: self.store.listing(k, most=m) for k, m in (("new", 300), ("sent", 300), ("later", 300), ("done", 60))}
            # A page that is open, or on its way up, is on its pile however long ago it was put there: the bar over it needs its row.
            there = {r["id"] for rows in piles.values() for r in rows}
            for id in dict.fromkeys([*self.docs, *(self.wanted or ())[1:2]]):
                row = None if id in there else self.store.card(id)
                if row:
                    piles[row["status"]].append(row)
            return {"v": self.v, "theme": theme(), "counts": self.store.counts(), "piles": {k: self.asks_delight(rows) for k, rows in piles.items()},
                    "wanted": self.wanted, "late": self.late, "changed": [i for i, c in self.changed.items() if c], "now": time.time(), "fetched": self.fetched,
                    "strike": strike_settings(config()), "ground": ground(), "leave": self.leave}

    def wait(self, since):
        end = time.time() + 25
        with self.news:
            while self.v <= since and time.time() < end:
                self.news.wait(end - time.time())
            if self.v <= since:
                return {"v": self.v, "same": True}  # nothing new, so the cards are not built again
        return self.model()

    # ---- opening a page ----
    def open(self, id):
        with self.lock:
            self.store.look(id)
            page = self.store.get(id)
            path = Path(page["path"])
            if not path.is_file():
                raise ValueError(f"{path} is gone from the disk")
            self.store.update(id, opened=time.time())
            self.showing = id
            if not (page["session"] or page["seat"] or page["pid"] or id in self.sought):
                self.sought.add(id)
                threading.Thread(target=self.whose, args=(page,), daemon=True).start()
            token = hmac.new(self.key, str(path).encode(), hashlib.sha256).hexdigest()[:32]
            named = apps.of(page)
            held = [] if word("apps") == "straight" else [x for x in named if x not in json.loads(page["apps_ok"] or "[]")]
            url, nonce = self.sites.open(token, id, path, [x for x in named if x not in held]), secrets.token_urlsafe(16)
            try:
                notes, concurs, _ = self.store.notes_of(page)
            except ValueError:
                notes, concurs = {}, {}  # the page can be read all the same; saving a note into it says what is wrong
            raw, kind, boot = path.read_bytes(), page["kind"], ""
            if kind == "brief":
                meta = pages.brief_meta(raw.decode("utf-8"))
                save = url.removesuffix(quote(str(path))) + "/.hotiron/save"
                boot = "window.BRIEF_REVIEW=Object.freeze(" + serve.script({"save": save, "document": meta["id"], "revision": meta["revision"]}) + ");"
            elif kind == "kit":
                # The file is the record. Anything older the browser holds would hide it.
                boot = "try{Object.keys(localStorage).forEach(function(k){if(/^(notes|concurs|notes-sync):/.test(k))localStorage.removeItem(k)})}catch(e){}"
            self.docs[id] = {"kind": kind, "opened": time.time_ns() // 1_000_000, "base": {"notes": notes, "concurs": concurs}, "at": [nonce, 0],
                             "concurs_kept": kind == "kit" and b"report-concurs" in raw[pages.find_notes_js(raw.decode("latin-1")) or 0:], "error": ""}
            self.changed[id] = False
            shot = self.store.home / f"thumbs/{id}.png"
            own = {"nonce": nonce, "kind": kind, "name": path.name, "theme": theme()}
            if kind in ("plain", "markdown"):
                own["notes"] = notes  # from the file: a script in the page could write others where it shows them
            # A page built before its notes could bring a passage forward is given that here. One that has it keeps its own.
            forward = "\nup(() => {" + (ROOT / "web/forward.js").read_text() + "\n});" if kind in ("brief", "kit") else ""
            return {"id": id, "kind": kind, "url": url, "apps": held, "boot": boot, "nonce": nonce, "photograph": not shot.exists() or shot.stat().st_mtime < path.stat().st_mtime,
                    "guest": "(function(){const ART=" + serve.script(own) + ";\n" + (ROOT / "web/guest.js").read_text() + forward + "\n})();"}

    def whose(self, page):
        """A page that came in by a click or a link has no agent, so its notes could go to nobody who knows it. The
        agent that made it, or showed it, is found in its own conversation; the button then says where a press would go."""
        try:
            path = page["path"]
            found = wake.maker(path, min(os.stat(path).st_mtime, page["added"]) - 60)
            if not found:
                return
            window = doors.holding(found["session"])
            with self.lock:
                now = self.store.get(page["id"])
                if now and not (now["session"] or now["seat"] or now["pid"]):  # nobody handed it over meanwhile
                    self.store.update(page["id"], **found, window=window)
            self.bump()
        except Exception as e:  # the page can be read all the same
            print(f"hotiron: {e}", file=sys.stderr)

    def draw(self, id):
        """The page itself, as bytes to show and any extra headers."""
        with self.lock:
            page = self.store.get(id)
            raw = Path(page["path"]).read_bytes()
            if page["kind"] != "markdown":
                return raw, {}
            return serve.markdown(page, raw, self.store.notes_of(page)[0], theme()), {"Content_Security_Policy": MARKDOWN_MAY}

    # ---- notes coming in from a page ----
    def pull(self, id, state):
        """What the page shows now. Anything new since last time goes into the file."""
        with self.lock:
            doc, page = self.docs.get(id), self.store.get(id)
            if not doc or not page or doc["kind"] == "brief" or not isinstance(state, dict):
                return
            at = state.get("at")
            if not isinstance(at, list) or len(at) != 2 or at[0] != doc["at"][0] or at[1] <= doc["at"][1]:
                return  # an older look at the page, or at the page as it was before it was loaded again
            after = {"notes": state.get("notes") or {}, "concurs": (state.get("concurs") or {}) if doc["concurs_kept"] else {}}
            doc["at"] = at
            edits = pages.diff({"notes": doc["base"]["notes"], "concurs": doc["base"]["concurs"] if doc["concurs_kept"] else {}}, after)
            if not edits:
                return
            path, anchors = Path(page["path"]), [a for a in state.get("anchors") or [] if a.get("nid")]
            try:
                if doc["kind"] == "markdown":
                    self.store.save_markdown(path, edits, anchors)
                else:
                    for again in range(3):
                        try:
                            pages.save_loose(path, edits, anchors, str(state.get("label") or path.name), doc["concurs_kept"], doc["kind"] == "plain")
                            break
                        except pages.Refused as e:
                            if e.kind != "Changed" or again == 2:
                                raise
            except (OSError, ValueError) as e:
                doc["error"] = str(e)
                self.rescue(f"{id}-{doc['opened']}", page, after)  # one for each time it was opened, so a later one never replaces it
                raise ValueError(f"Not saved: {e}. Your notes are kept in {self.store.home}/unsaved")
            doc["base"], doc["error"] = after, ""
            self.settle(id)
        self.bump()

    def rescue(self, name, page, state):
        d = self.store.home / "unsaved"
        d.mkdir(exist_ok=True, mode=0o700)
        (d / f"{name}.json").write_text(json.dumps({"path": page["path"], **state}, ensure_ascii=False, indent=1))

    def settle(self, id):
        """Take in our own write, so it is not mistaken for the agent's."""
        if self.store.look(id):
            self.changed[id] = True
        self.store.recount(id)

    def save(self, id, request):
        with self.lock:
            page = self.store.get(id)
            got = pages.save_brief(Path(page["path"]), request)
            lost = got.pop("lost", None)
            if lost:  # notes on passages the rebuilt page no longer has: kept, and said
                gone = {}
                for e in lost:
                    if e.get("op") == "add" and isinstance(e.get("note"), dict):
                        gone.setdefault(e["anchor"], []).append(e["note"])
                self.gone.setdefault(id, set()).update(self.store.keys(gone, {}))  # a send no longer waits for these
                kept = f"{id}-gone-{int(time.time() * 1000)}"
                self.rescue(kept, page, {"notes_on_passages_now_gone": lost})
                self.late = {"id": time.time(), "said": f"The agent rebuilt {page['title'] or 'this page'} without the passages {len(lost)} of your notes were on. They are kept in {self.store.home}/unsaved/{kept}.json"}
                self.bump()
            before = self.store.get(id)
            self.settle(id)
            after = self.store.get(id)
        if (before["notes"], before["unsent"]) != (after["notes"], after["unsent"]):
            self.bump()
        return got

    # ---- answers going out ----
    def send(self, id, state, shown=None, session=None):
        """`shown` is where the button said a press would put the notes: "send" or "wake" for the agent that made the page, or
        the place agent.place named. `session` is whose they would be, from agent.whose."""
        self.pull(id, state)
        if self.docs.get(id, {}).get("kind") == "brief" and isinstance(state, dict):
            # The page saves for itself; nothing goes out until the file holds what is on screen.
            on_screen = set(self.store.keys(state.get("notes") or {}, state.get("concurs") or {})) - self.gone.get(id, set())
            end = time.time() + 4
            while True:
                with self.lock:
                    notes, concurs, _ = self.store.notes_of(self.store.get(id))
                if on_screen <= set(self.store.keys(notes, concurs)):
                    break
                if time.time() > end:
                    raise ValueError("Your newest notes haven't reached the file yet, so nothing was sent. Send again in a moment; copy map at the foot of the page holds every note meanwhile")
                time.sleep(0.1)
        with self.lock:
            message, page, held = self.store.compose(id), self.store.get(id), self.store.held(id)
            if page and session is not None and session != agent.whose(page):  # asked here, where the notes are taken: saving them can wait seconds
                raise ValueError("Another agent has taken this page over since the button was drawn, so nothing was sent. Send again to send to that one")
            if not message:
                raise ValueError("Nothing new to send. Your last notes are kept for the agent, and Ctrl+Shift+C copies them" if held
                                 else "Nothing new to send. Ctrl+D marks the page done")
            passed = str((state or {}).get("passed") or "").strip()
            text = message["text"] + (f"\n{passed}\n" if passed else "")
            listening = self.store.listening(id)
            if listening and not self.direct(shown):  # it would take them at once, and the button named another place
                raise ValueError("The agent that made this page is waiting for your notes again, so nothing was sent. Send again to send to that one")
            number = self.store.send(id, text, message["keys"])
            self.handing.add(number)
        return self.labelled(id, number, lambda: self.hand(page, number, text, len(message["keys"]), listening, shown))

    def direct(self, shown):
        """Whether a send may be put in front of the agent that made the page: the button said so, or the person's settings
        say a send lands wherever it can."""
        return word("new_agent") == "straight" or not shown or shown in ("send", "wake")

    def send_on(self, id, number, to):
        """The person was shown where a send would go instead, and said yes: it goes there, and nowhere else. `to` is the
        place their card named, from agent.place."""
        with self.lock:
            page, row = self.store.get(id), self.store.one("select text,state from sends where id=? and page=?", number, id)
            asked = self.asked.pop(number, None)
            if not (page and row and asked and asked.pop("session_of") == agent.whose(page)):
                raise ValueError("That send isn't waiting for an answer any more")
            if not self.store.move(number, "held", "waiting"):
                raise ValueError("An agent has picked those notes up already, so nothing was started")
            self.handing.add(number)

        def go():
            with self.lock:
                if not self.store.carry(number, "hotiron-" + secrets.token_hex(12)):
                    return {**asked, "state": "delivered", "good": True}
                whole = self.whole(number, row["text"])
            return self.landed(page, number, row["text"], self.reopen(page, number, whole, asked, to), asked)
        return self.labelled(id, number, go)

    def labelled(self, id, number, go):
        try:
            got = go()
            # Only a send an agent took, or that Terminal Delight holds for it, goes on the page as sent.
            if got["state"] in ("delivered", "waiting"):
                word = "sent to" if got["state"] == "delivered" else "queued for"
                why = self.relabel(id, f"{word} {got['who']}, {notes_said(got['n'])}, {when()}", number)
                if why:
                    got["unlabelled"] = why
        finally:
            self.handing.discard(number)  # labelled first, so a receipt never finds the label of the send before
        return got

    # ---- the page's own label: what was decided about it, and when ----
    def relabel(self, id, text, number=None):
        """Write the label into the page, and on the send it is about. Returns what went wrong, or '' when it is there."""
        with self.lock:
            page = self.store.get(id)
            if not page:
                return "the page is gone from the list"
            try:
                self.store.relabel(page, text, number)
            except (OSError, ValueError) as e:
                return f"the label couldn't be written into the file ({e})"
        self.bump()
        return ""

    def label_now(self, page):
        try:
            return self.store.label_of(page)
        except (OSError, ValueError):
            return None

    def about(self, page, number):
        """Whether the page's label is about this send: what happens to one send never rewrites what is said of another."""
        try:
            return bool(page) and self.store.about(page, [number])
        except (OSError, ValueError):
            return False

    def whole(self, number, text):
        """A send as its agent gets it: first the earlier ones it takes along."""
        return "".join(("(These may have reached you once already.)\n" if maybe(r["via"]) else "") + r["text"].rstrip() + "\n\n" for r in self.store.carried(number)) + text

    def hand(self, page, number, text, n, listening, shown=None):
        """Into the agent's prompt, with any earlier answers that never reached it first, so "the earlier ones" are ones it has.
        Those are this send's from before it goes until it is refused; the clipboard only ever gets what is new."""
        self.bump()
        there = {"who": page["agent"] or "the agent", "n": n, "can_go": bool(page["window"] or page["seat"] or page["pid"])}
        if listening:
            end = time.time() + 5
            while time.time() < end:
                with self.lock:
                    if self.store.one("select state from sends where id=?", number)["state"] == "delivered":
                        return {**there, "state": "delivered", "good": True}
                time.sleep(0.1)
        key = "hotiron-" + secrets.token_hex(12)
        with self.lock:
            if not self.store.carry(number, key):
                return {**there, "state": "delivered", "good": True}
            whole = self.whole(number, text)
        # The agent that made the page is tried only when that is where the button said they would go.
        got = doors.deliver(page, key, whole) if self.direct(shown) else doors.answer("refused", "", "not_shown")
        if got["state"] == "refused" and got["code"] != "unknown_state":  # an answer nobody here can read may have been a yes
            there["because"] = got["why"]
            got = self.reopen(page, number, whole, there, None if word("new_agent") == "straight" else shown or "send")
        return self.landed(page, number, text, got, there)

    def landed(self, page, number, text, got, there):
        """What the window is told, once a send has gone somewhere, nowhere, or waits for the person's word."""
        if got["state"] == "ask":  # kept, exactly as a refused one is, until they answer
            self.stands(number, doors.answer("refused"), "")
            self.asked[number] = {k: v for k, v in there.items() if k in ("who", "n", "because")} | {"session_of": agent.whose(page)}
            return {**there, "state": "ask", "send": number, "why": "", "good": False, "can_go": False, "clip": self.copy(text)}
        self.stands(number, got, page["window"] and page["session"])
        if got["state"] in ("delivered", "waiting"):
            return {**there, "state": got["state"], "why": got["why"], "good": True}
        there["clip"] = self.copy(text)
        if got["state"] == "unknown":
            return {**there, "state": "unknown", "why": got["why"], "good": False}
        return {**there, "state": "copied", "why": got["why"], "good": False}

    def reopen(self, page, number, whole, there, may=None):
        """The page's agent didn't take the notes. A conversation nobody has open is woken with them, one that is open gets a
        copy started beside it, and without one a new agent is told them. `may` is the one of those the person was shown
        before they sent, to its agent, conversation and folder: any other is asked about first, and nothing is started or
        written meanwhile. It is looked up once here, and what was compared is what opens. None is any of them, for a
        person whose settings say a send always lands somewhere.
        The notes file and the send's record of it are written before Terminal Delight is asked, so a Hotiron that stops
        while it answers still knows where the notes went. The send waits until they are in that agent's conversation
        (chase looks): a tab that opened and then failed, or one Terminal Delight is still asking about, never counts
        as delivered, and the database, not this process, says a conversation is already being woken."""
        found, at = agent.place(page)
        how, cwd, copy = at["how"], at["cwd"], at["how"] == "copy"
        if may is not None and at["to"] != may:
            if not agent.ready(page):  # with nowhere to open one there is nothing to ask
                return doors.answer("refused", "Terminal Delight isn't running, so no agent was opened", "not_opened")
            there.update(how=how, to=at["to"], opens=at["agent"].capitalize(), session=at["session"][:8], folder=agent.short(cwd))
            return doors.answer("ask")
        # A harness whose conversation Hotiron can't read is never seen to have the notes.
        watch = bool(found) or at["agent"] in wake.HARNESS.values()
        told = agent.note(page, agent.copy_brief(page, whole) if copy else whole if found else agent.answer_brief(page, whole))
        with self.lock:
            if found and self.store.waking(found["transcript"]):
                os.unlink(told)
                return doors.answer("refused", f"{'The new agent' if copy else page['agent']} is still waking with your last notes. Send these again in a moment", "waking")
            w = {"told": told, "transcript": (found or {}).get("transcript", ""), "start": os.path.getsize(found["transcript"]) if found else 0, "watch": watch, "copy": copy}
            self.store.move(number, "queued", "queued", via=json.dumps(w))
        title = page.get("title") or Path(page["path"]).name
        opened = agent.open_agent(page, whole, pickup=not found, cwd=cwd, name=at["agent"], woken=found, told=told, names=(Path(cwd).name or "Home", short_title(title)))
        if opened["state"] == "failed":
            return doors.answer("refused", opened["said"], "not_opened")
        # Terminal Delight asking the person first, or not answering, leaves the tab theirs to open later: it has a day.
        with self.lock:
            self.store.move(number, "queued", "queued", via=json.dumps({**w, "asked": opened["state"] != "opening", "who": opened.get("who", "")}))
        self.opened[page["id"]] = opened.get("window") or 0
        there.update(who="a new agent" if copy or not found else f"{page['agent']}, woken", how=how,
                     asks=opened["state"] != "opening", session=found["session"][:8] if found else "", can_go=bool(opened.get("window")))
        return doors.answer("waiting", opened["said"])

    def took(self, r):
        """A woken or new agent has the notes once they are in its conversation. Until then they wait, and after
        WOKE_WAIT, or a day when Terminal Delight asked the person first, they go back to being kept, with the earlier
        ones they carried, said to be a possible repeat, and the person is told. So do those of an agent whose
        conversation Hotiron can't read. Kept ones are still looked for a day, so notes read late count as delivered,
        not sent again."""
        w = woke(r["via"])
        if not w:
            return False
        page, number, watch = json.loads(r["dest"] or "{}"), r["id"], w.get("watch", True)
        has = wake.has(w, r["made"])
        if r["state"] == "held":
            if has:
                with self.lock:
                    self.store.caught_up(r, has)
                self.bump()
        elif has:
            with self.lock:
                self.store.follow_copy(r["page"], w, has)
            self.stands(number, doors.answer("delivered"), "")
        elif time.time() - r["made"] > (LOOK_LATE if w.get("asked") else WOKE_WAIT):
            with self.lock:
                if not self.store.keep(number, unsure=True):  # what it carried may have reached the agent too
                    return True
                ours = self.about(self.store.get(r["page"]), number)
            with contextlib.suppress(OSError):
                os.utime(w["told"], (time.time(), time.time()))  # a tab opened late still finds its notes: agent.note clears out old files
            if ours:
                self.relabel(r["page"], (f"kept for {page.get('agent') or 'the agent'}, not yet read" if watch else "kept for the agent: Hotiron couldn't see whether a new one read them") + f", {when()}", number)
            title = page.get("title") or "a page"
            self.late = {"id": time.time(), "said": (f"The agent opened for your notes on {title} hasn't read them" if watch else f"Hotiron can't see whether the agent opened for your notes on {title} read them")
                         + ". They are kept, and Ctrl+Shift+C copies them"}
            self.bump()
        return True

    def stands(self, number, got, window):
        """Write down what a door said about an answer. Refused ones are kept for the agent's next look, with the earlier
        ones they took along."""
        to = {"delivered": "delivered", "refused": "held"}.get(got["state"])
        unsure = got["state"] == "unknown" and not window  # nobody to ask again: kept, and said to be a possible repeat
        if to or unsure:
            with self.lock:
                if to == "delivered":
                    moved = self.store.move(number, "queued", "delivered")
                else:  # an agent that never opened never had its notes file
                    moved = self.store.keep(number, via="unsure" if unsure else "" if got["code"] == "not_opened" else None, unsure=unsure)
                row = self.store.one("select p.* from sends s join pages p on p.id=s.page where s.id=?", number) if moved and to == "delivered" else None
                was = self.label_now(row) if row else None
                ours = bool(was) and was.startswith("queued for ") and self.about(row, number)
            if ours:  # Terminal Delight held it, and now its agent has it
                self.relabel(row["id"], "sent to " + was.removeprefix("queued for "), number)
            self.bump()

    def follow(self):
        """Terminal Delight can hold notes for hours while its agent works. Ask how they stand until it says."""
        for n in itertools.count(1):
            time.sleep(2)
            self.chase(late=n % 15 == 0)

    def chase(self, late=True):
        """Ask about every queued answer once. Each goes where it was sent, whoever has the page now. Ones already given up
        on are looked for in every conversation on the machine, for a day, so not at every look."""
        with self.lock:
            rows = [r for r in self.store.queued() if r["id"] not in self.handing]
            kept = self.store.unread(time.time() - LOOK_LATE) if late else []
        for r in kept:
            try:
                self.took(r)
            except Exception as e:
                print(f"hotiron: {e}", file=sys.stderr)
        for r in rows:
            try:
                if self.took(r):
                    continue
                page = json.loads(r["dest"] or "{}")
                if not (page.get("window") and page["session"]):  # another door answers once; this one was cut off while asking
                    self.stands(r["id"], doors.answer("unknown"), "")
                    continue
                got = doors.ask_delight(page, "deliver", key=r["via"], text=self.whole(r["id"], r["text"]))
                if got["state"] == "refused":
                    self.late = {"id": time.time(), "said": f"Your notes on {page['title'] or Path(page['path']).name} didn't reach {page['agent'] or 'the agent'}: {got['why']}. They are kept for its next look, and Ctrl+Shift+C copies them"}
                self.stands(r["id"], got, page["window"])
            except Exception as e:  # one bad answer must not end the asking
                print(f"hotiron: {e}", file=sys.stderr)

    def picture(self, id, data):
        """A picture pasted into a note, kept as a file the agent can open."""
        raw = base64.b64decode(data, validate=True)
        if not raw.startswith((b"\x89PNG", b"\xff\xd8\xff")) or len(raw) > MOST_PICTURE:
            raise ValueError("That picture is too big to keep, or isn't a PNG or a JPEG")
        d = self.store.home / "pictures"
        d.mkdir(exist_ok=True, mode=0o700)
        name = self.slug(id)
        n = 1
        while True:
            f = d / f"{name}-{n}.{'png' if raw[0] == 0x89 else 'jpg'}"
            try:
                with f.open("xb") as out:
                    out.write(raw)
                return {"path": str(f)}
            except FileExistsError:
                n += 1

    def media(self, url):
        """The file behind a picture, a film, a sound or a link to a paper on an open page: what a drag carries and a zoom shows."""
        f = self.sites.file(url) or links.local_path(url)
        if f is None:
            return {"uri": url, "remote": True} if re.match(r"https?://", url) and not re.match(r"https?://([^/]*\.)?(localhost|127\.|\[)", url) else {}
        f = f.resolve()
        return {"uri": f.as_uri(), "path": str(f)} if f.is_file() and (re.match("(image|audio|video)/", serve.kind(f)) or f.suffix.lower() in links.PAPERS) else {}

    def unpack(self, id, kind, data):
        """One that is written inside the page itself, or drawn there, made into a file so it can be carried."""
        ext = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp", "image/avif": "avif", "image/svg+xml": "svg", "audio/mpeg": "mp3", "audio/wav": "wav",
               "audio/x-wav": "wav", "audio/ogg": "ogg", "audio/mp4": "m4a", "video/mp4": "mp4", "video/webm": "webm"}.get(kind.split(";")[0].strip().lower())
        raw = base64.b64decode(data)
        if not ext or not raw:
            return {}
        d = self.store.home / "carried"
        d.mkdir(exist_ok=True, mode=0o700)
        f = d / f"{self.slug(id)}-{hashlib.sha256(raw).hexdigest()[:8]}.{ext}"
        if not f.exists():
            f.write_bytes(raw)
        return {"uri": f.as_uri(), "path": str(f)}

    def slug(self, id):
        return re.sub(r"[^a-z0-9]+", "-", Path(self.store.get(id)["path"]).stem.lower()).strip("-")[:40] or "page"

    def slow(self, a):
        """The window stood still. Write down what else was going on, so a slow day leaves evidence."""
        busy = doors.run(["nvidia-smi", "--query-gpu=utilization.gpu,utilization.decoder,memory.used", "--format=csv,noheader"], seconds=5)[1] if shutil.which("nvidia-smi") else ""
        with (self.store.home / "slow.log").open("a") as f:
            f.write(json.dumps({"at": time.strftime("%F %T"), "stood_still_ms": int(a.get("ms") or 0), "page": a.get("id"), "load": os.getloadavg()[0], "gpu": busy or None}) + "\n")

    def copy(self, text):
        """Onto the clipboard. False when it didn't get there: the notes are kept either way, and a send must still say how it ended."""
        try:
            return subprocess.run(["wl-copy"], input=text, text=True, timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    # ---- hands, and the words of a note said aloud ----
    def hands(self):
        """Give the camera view an address, or say what has to be fetched first."""
        if not hands.ready():
            return {"need": {"megabytes": round(hands.TOTAL / 1e6), "fetching": self.fetched is not None, "near": hands.near() is not None}}
        return {**self.eye.on(), "theme": theme()}

    def fetch(self):
        with self.lock:
            if self.fetched is not None:
                return
            self.fetched = 0

        def on(done):
            if done - self.fetched > 400000:
                self.fetched = done
                self.bump()
        try:
            hands.fetch(on)
        finally:
            self.fetched = None
            self.bump()

    def voxtype(self, *a, wait=5):
        return subprocess.run(["voxtype", *a], capture_output=True, text=True, timeout=wait, stdin=subprocess.DEVNULL)

    def dictate(self):
        """Omarchy's own dictation hears the note. Hotiron never opens the microphone itself."""
        if not shutil.which("voxtype"):
            raise ValueError("Dictation isn't set up here, so type the note")
        said = runtime() / f"said-{secrets.token_hex(8)}.txt"
        with self.lock:
            if self.said:
                raise ValueError("Your dictation is busy with something else, so type the note")
            self.said = said  # claimed: a second press meanwhile is turned away
        try:
            try:
                state = json.loads(self.voxtype("status", "--format", "json").stdout)["class"]
            except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
                state = None
            if state != "idle":
                raise ValueError("Your dictation is busy with something else, so type the note" if state else "Dictation isn't running, so type the note")
            if self.voxtype("record", "start", f"--file={said}").returncode:
                raise ValueError("Dictation wouldn't start, so type the note")
        except BaseException:
            with self.lock:
                if self.said == said:
                    self.said = None
            raise

    def heard(self):
        with self.lock:
            said, self.said = self.said, None
        if not said:
            return ""
        try:
            got = self.voxtype("record", "stop", "--wait", "--timeout", "90", "--wait-file", str(said), wait=100)
            if got.returncode not in (0, 3):  # 3: it heard nothing
                raise ValueError("The dictation didn't come back. It may still be in your dictation history")
            return said.read_text(errors="replace").strip() if got.returncode == 0 and said.exists() else ""
        except subprocess.TimeoutExpired:
            raise ValueError("The dictation didn't come back. It may still be in your dictation history") from None
        finally:
            said.unlink(missing_ok=True)

    def hush(self):
        """Stop listening and keep nothing. Only ever a recording that was started here.
        The recording stays ours until dictation says it stopped, so a failed stop is said and can be tried again."""
        with self.lock:
            said = self.said
        if not said:
            return ""
        try:
            stopped = self.voxtype("record", "cancel").returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            stopped = False
        if not stopped:
            return "Dictation may still be listening. Stop it with its own key"
        with self.lock:
            if self.said == said:
                self.said = None
        said.unlink(missing_ok=True)
        return ""

    # ---- everything the window can ask ----
    def act(self, a):
        do, id = a.get("do"), a.get("id")
        if do == "find":
            # The window matches the file names itself (window/fuzzy.js) and says which pages those are: `named` hold every word
            # as typed and come first, `near` only its letters in order and come after the pages with the words in them.
            q = str(a.get("q", ""))[:200]
            named, near = ([int(i) for i in a.get(k) or []][:30] for k in ("named", "near"))
            with self.lock:
                if not q.strip():
                    return {"rows": self.pictured([r for k in PILES for r in self.store.listing(k, most=40)])}
                worded = self.store.listing(query=q, most=60)
                found = {r["id"]: r.get("found", "") for r in worded}
                rows = {r["id"]: r for r in self.store.cards(named) + worded + self.store.cards(near)}
                order = dict.fromkeys(named + list(found) + near)
                return {"rows": self.pictured([{**rows[i], "found": found.get(i, "")} for i in order if i in rows])}
        elif do == "files":
            with self.lock:
                return {"files": self.store.files()}
        elif do == "open":
            got = self.open(id)
            self.bump()
            return got
        elif do == "pull":
            self.pull(id, a.get("state"))
            return {}
        elif do == "send":
            return self.send(id, a.get("state"), a.get("shown"), a.get("session"))
        elif do == "send on":  # their yes to the card that said where the notes would go instead
            return self.send_on(id, int(a["send"]), str(a.get("to")))
        elif do == "doing":  # what a card's agent is doing; "agent" is the agent button, which opens one
            try:
                return {"agent": self.agent(id)}
            except Exception:
                return {"agent": None}  # a card that says nothing new is all that is lost
        elif do == "route":  # what a press of send will do, for the button
            with self.lock:
                page = self.store.get(id)
            if not page:
                return {"how": "send"}
            try:
                state = self.agent(id)
                closed = bool(page["window"] and page["session"]) and not doors.where(page["window"])
                got = wake.route(page, state, window_open=not closed, listening=self.store.listening(id))
                if got["how"] not in ("send", "wake"):
                    at = agent.place(page)[1]
                    got = {"how": at["how"], "to": at["to"], "agent": page["agent"] if at["session"] else at["agent"].capitalize(), "folder": agent.short(at["cwd"])}
            except Exception:
                return {"how": "send"}  # a button that says what it always said is all that is lost
            got["session"] = agent.whose(page)  # handed back with the press, which is for this conversation and no other
            if got.get("cwd"):
                got["folder"] = agent.short(got.pop("cwd"))
            return got
        elif do == "go":
            with self.lock:
                page = self.store.get(id)
            if a.get("opened") and self.opened.get(id):  # the tab this send opened is in front there already
                return {} if doors.focus(self.opened[id]) else {"said": "Terminal Delight couldn't be brought to the front", "good": False}
            went, why = doors.go(page)
            return {} if went and not why else {"said": why, "good": went}
        elif do == "agent":  # the agent button, pressed or dropped: only the window's own address reaches this
            project, cwd = str(a.get("project") or ""), None
            with self.lock:
                if project:  # dropped on a project's name: a new agent where that project's newest page is
                    page = self.store.one("select * from pages where project=? order by added desc limit 1", project)
                    if not page:
                        return {"said": f"No page in {project} is left on the list, so no agent was opened", "good": False}
                    page, id = dict(page), "project:" + project
                else:
                    page = self.store.get(id) if id else None
                    if id and not page:
                        return {"said": "That page has gone from the list, so no agent was opened", "good": False}
                if a.get("hotiron"):  # dropped on Hotiron's own name: a new agent in Hotiron itself
                    page, id, cwd = None, "hotiron", repository(ROOT) or str(ROOT)
                pickup = bool(a.get("pickup") and page and not project)
                notes = self.store.compose(id, every=True) if pickup and not a.get("dry") else None
            if a.get("dry"):
                return agent.where(page, cwd)
            with self.lock:  # Terminal Delight can take a while to open one; a second press meanwhile opens no second agent
                if id in self.opening:
                    return {"said": "An agent is opening there already", "good": False}
                self.opening.add(id)
            try:
                return agent.open_agent(page, notes and notes["text"], pickup, cwd)
            finally:
                with self.lock:
                    self.opening.discard(id)
        elif do == "picture":
            return self.picture(id, a["data"])
        elif do == "file":
            return self.media(a["url"])
        elif do == "bytes":
            return self.unpack(id, a["type"], a["data"])
        elif do == "attend":
            with self.lock:
                self.store.attend(id, a["parts"])
            return {}
        elif do == "shut":
            with self.lock:
                self.docs.pop(id, None)
            return {}
        elif do == "blank":  # the page's script runs, and nothing it draws comes out, though it was woken and opened again
            self.blank = True
            return {}
        elif do == "slow":
            self.slow(a)
            return {}
        elif do == "pin":
            with self.lock:
                self.store.pin(id)
        elif do == "done":
            with self.lock:
                page = self.store.get(id)
                was = self.label_now(page)
                self.store.set_status(id, "done")
                if not (was or "").startswith("done"):
                    self.store.update(id, label_was=was)
            why = self.relabel(id, f"done, {when()}")
            if why:
                self.bump()
                return {"said": f"Done, but {why}", "good": False}
        elif do == "back":
            with self.lock:
                page = self.store.get(id)
                if page["later"] and page["status"] != "done":
                    self.store.update(id, later=None)  # unpinned: back where it stood, with its agent or needing you
                else:
                    self.store.set_status(id, "new")
                self.store.update(id, label_was=None)
            # Undone: the page says again what it said before it was marked done.
            if page["status"] == "done" and (self.label_now(page) or "").startswith("done"):
                self.relabel(id, page["label_was"])
        elif do == "forget":
            with self.lock:
                self.store.forget(id)
        elif do == "settings":
            return self.settings()
        elif do == "screen":
            set_word("screen", a.get("to"))
            return {**self.settings(), "said": "Next time it opens " + ("on the upright screen, when there is one" if a["to"] == "tall" else "where you are") + ", until you keep a place", "good": True}
        elif do in ("new_agent", "links", "apps"):
            set_word(do, a.get("to"))
            return self.settings()
        elif do == "strike":
            set_strike(a.get("key"), a.get("to"))
            self.bump()  # the strike's settings travel in the model, so the next send plays them
            return {**self.settings(), "said": "", "good": True}
        elif do == "hands":
            return self.hands()
        elif do == "hands-off":
            self.eye.off()
            return {}
        elif do == "hands-fetch":
            self.fetch()
            return self.hands()
        elif do == "listen":
            self.dictate()
            return {}
        elif do == "heard":
            return {"text": self.heard()}
        elif do == "hush":
            why = self.hush()
            return {"said": why, "good": False} if why else {}
        elif do == "link":
            here = self.sites.file(a["url"])
            url = here.as_uri() if here else a["url"]
            if links.leaves(url):  # out to the web or the mail: shown to the person first, whole, and opened only on their yes
                own = self.own_link(id, url, a.get("pressed"))
                if own and word("links") == "straight":
                    return {"said": f"Opened in {links.follow(own)[1]}", "good": True}
                return {"leave": {**links.shown(own or url), "own": bool(own)}}
            what, where = links.follow(url)
            if what == "sent":
                return {"said": f"Opened in {where}", "good": True}
            if what == "paper":  # read over the page, and dragged from there into any program
                f = where.resolve()
                return {"paper": {"uri": f.as_uri(), "path": str(f), "name": where.name}}
            with self.lock:
                page = self.store.find(where) or self.store.add(where, status="done")
            return {"show": page["id"]}
        elif do == "elsewhere":
            links.elsewhere(a["url"])
            return {"said": "Opened in your PDF program", "good": True}
        elif do == "leave":  # that yes. The address is the one the card showed, letter for letter
            if a["url"] != links.shown(a["url"])["url"]:
                raise ValueError("That isn't the address you were shown")
            where = links.follow(a["url"])[1]
            if a.get("always"):
                set_word("links", "straight")
            return {"said": f"Opened in {where}" + (". Links you click open straight away from now on. Settings, Reading changes that" if a.get("always") else ""), "good": True}
        elif do == "app":  # their yes to the running apps the card named, for this page
            with self.lock:
                page = self.store.get(id)
                self.store.update(id, apps_ok=json.dumps(sorted({*json.loads(page["apps_ok"] or "[]"), *(x for x in a.get("apps") or [] if x in apps.of(page))})))
            if a.get("always"):
                set_word("apps", "straight")
            return {}
        elif do == "browser":
            links.browser(Path(self.store.get(id)["path"]).as_uri())
            return {}
        elif do == "under":  # where on the desktop the window stands, for the wallpaper the strike breaks into
            return {"under": home.under(self.child.pid) if self.child and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") else None}
        elif do == "home":
            if not (self.child and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")):
                return {"said": "Only Hyprland can keep the window's place", "good": False}
            said, good = home.remember(self.child.pid, self.store.home / "place.json")
            return {**self.settings(), "said": said, "good": good}
        elif do == "path":  # the file pill over the open page
            with self.lock:
                page = self.store.get(id)
            if not page:
                return {"said": "That page has gone", "good": False}
            good = self.copy(page["path"])
            return {"said": ("Copied " if good else "The clipboard didn't take ") + page["path"].replace(str(Path.home()), "~", 1), "good": good}
        elif do == "copy":
            with self.lock:
                page = self.store.get(id)
                m, kept = self.store.compose(id), self.store.kept(id)
            words = "\n".join(filter(None, (kept, m and m["text"])))
            good, what = self.copy(words or page["path"]), "Notes" if words else "Path"
            return {"said": f"{what} copied" if good else f"{what} not copied: the clipboard didn't take {'them' if words else 'it'}", "good": good}
        else:
            raise ValueError("unknown request")
        self.bump()
        return {}

    def own_link(self, id, url, pressed):
        """The address the person pressed, as the open page's own file has it, or None: then they are asked."""
        with self.lock:
            page = self.store.get(id) if id and pressed else None
        try:
            return links.written(Path(page["path"]).read_bytes(), url, str(pressed)) if page else None
        except OSError:
            return None

    def settings(self):
        """What the settings card shows that the window can't know itself: the kept place and the screen, and where each is written."""
        kept = home.load(self.store.home / "place.json")
        place = None
        if kept:
            side, size = home.SAID.get(kept.get("side")), kept.get("size") or []
            place = " ".join(filter(None, [side, kept["monitor"] + ",", f"workspace {kept['workspace']}"])) + (f", {size[0]} × {size[1]}" if len(size) == 2 else "")
        tilde = lambda f: str(f).replace(str(Path.home()), "~", 1)
        return {"place": place, "screen": word("screen"), "new_agent": word("new_agent"), "links": word("links"), "apps": word("apps"), "keeps": bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")), "tuned": STRIKE,
                "ranges": {k: r[1:] for k, r in STRIKE_RANGES.items() if len(r) == 3},
                "files": {"window": tilde(self.store.home / "window.ini"), "place": tilde(self.store.home / "place.json"), "config": tilde(config_file())}}

    # ---- staying current ----
    def tick(self):
        with self.lock:
            f = theme_file()
            now = (self.store.version(), f.stat().st_mtime if f else 0.0, ground())  # another wallpaper in the same theme counts too
            fresh = now != self.seen
            self.seen = now
            for id in list(self.docs):
                page = self.store.get(id)
                if page is None:
                    self.docs.pop(id)
                elif self.store.look(id):
                    self.changed[id] = fresh = True
        if fresh:
            self.bump()

    def focus(self):
        """Called up by the person: back to the place they keep it, with the keyboard."""
        if self.child and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            home.go_home(self.child.pid, self.store.home / "place.json") or doors.focus(self.child.pid)

    def place(self):
        """No title bar, as on the Strap, and on the upright monitor when there is one: that is where a page is read."""
        if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            return
        lua = 'if hl.plugin and hl.plugin.hyprbars then hl.window_rule({ match = { title = "^Hotiron$" }, ["hyprbars:no_bar"] = true }) end '
        try:
            mons = json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True, timeout=3).stdout)
            tall = next((m["name"] for m in mons if (m["width"] > m["height"]) == bool(m.get("transform", 0) % 2)), None)
            kept = home.load(self.store.home / "place.json")
            if kept and any(m["name"] == kept["monitor"] for m in mons):
                tall = kept["monitor"]  # it opens on the screen the person keeps it on, then goes to its place there
            if tall and len(mons) > 1 and (kept or word("screen") == "tall"):
                lua += ("if hotiron_rule then hotiron_rule:set_enabled(false) end "
                        f'hotiron_rule = hl.window_rule({{ match = {{ title = "^Hotiron$" }}, monitor = {json.dumps(tall)} }}) '
                        'hl.timer(function() hotiron_rule:set_enabled(false) end, { timeout = 10000, type = "oneshot" })')
            subprocess.run(["hyprctl", "eval", lua], capture_output=True, timeout=3)
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
            pass

    def control(self, sock):
        while True:
            try:
                c, _ = sock.accept()
            except OSError:
                return
            ask = {}
            with c:
                if self.child and self.child.poll() is not None:
                    continue  # the window has closed and this is on its way out: the caller waits, then starts the next
                try:
                    c.settimeout(3)
                    ask = json.loads(c.makefile().readline(65536))
                    # Answered first: a window that is slow to answer looks like no window to whoever asked.
                    c.sendall(b'{"ok":true}\n')
                except (OSError, ValueError):
                    pass
            if not isinstance(ask, dict) or not ask:
                continue
            try:
                if ask.get("open"):
                    self.want(ask["open"])
                elif ask.get("focus"):  # called up with no page in mind: the newest one that needs them
                    with self.lock:
                        newest = self.store.listing("new", most=1)
                    if newest:
                        self.want(newest[0]["id"], named=False)
                if ask.get("focus"):
                    threading.Thread(target=self.focus, daemon=True).start()
            except Exception as e:  # one bad call must not leave the window deaf to the next
                print(f"hotiron: {e}", file=sys.stderr)

    def run(self, sock, first):
        for d in ("thumbs", "browser"):
            (self.store.home / d).mkdir(exist_ok=True, mode=0o700)
        if first:
            self.want(first)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        threading.Thread(target=self.control, args=(sock,), daemon=True).start()
        threading.Thread(target=self.follow, daemon=True).start()
        self.place()
        log = self.store.home / "window.log"
        if log.exists() and log.stat().st_size:  # what the last window said is kept: it is all there is to go on after a crash
            os.replace(log, log.with_name("window.log.1"))
        log.write_bytes(b"")
        self.soft = steady()
        free = None if self.soft else room()
        if free is not None and free < ROOM:  # it would lose the card again and again, and the page would flash
            print(f"hotiron: the graphics card has {free} MiB free; pages are drawn without it", file=sys.stderr)
            self.soft, self.late = True, {"id": time.time(), "said": FULL}
        self.launch()
        # Open until the person closes it: a window the shell took down when it restarted comes back with the shell.
        was_open = self.store.home / "was-open"
        was_open.touch()
        told = []
        for s in (signal.SIGTERM, signal.SIGINT):
            signal.signal(s, lambda n, _f: (told.append(n), self.child.terminate()))
        self.store.tell_bar()
        while self.child.poll() is None or (not told and self.back()):
            try:
                self.tick()
                self.drawn()
            except Exception as e:  # the list must keep answering whatever one file does
                print(f"hotiron: {e}", file=sys.stderr)
            time.sleep(0.4)
        self.hush()
        sock.close()
        (runtime() / "desk.sock").unlink(missing_ok=True)
        if not told and self.child.returncode >= 0:  # closed by the person, or by the window for a reason it says below
            was_open.unlink(missing_ok=True)
        said = {3: "Neither the graphics card nor the processor would draw the window. The card does this when its memory is full. Open Hotiron again in a moment.",
                4: "The window couldn't make itself known to Hotiron, so it closed. Open Hotiron again.",
                **{c: "It crashed twice within a minute, so it was left closed. Your notes are saved. What it said is in ~/.local/state/hotiron/window.log" for c in CRASHES}}.get(self.child.returncode)
        if said:  # Main.qml ended it for a reason the person should hear
            print(f"hotiron: {said}", file=sys.stderr)
            try:
                subprocess.run(["notify-send", "-a", "Hotiron", "Hotiron could not draw its window" if self.child.returncode == 3 else "Hotiron's window closed", said], capture_output=True, timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                pass
        return 0 if self.child.returncode in (0, -signal.SIGTERM) else 1


    def launch(self):
        """The window. Once the graphics card has failed it, the page engine draws without the card."""
        env = {**os.environ, "QT_QUICK_CONTROLS_STYLE": "Basic", "QT_FORCE_STDERR_LOGGING": "1", "QT_WAYLAND_DISABLE_WINDOWDECORATION": "1"}
        env["QTWEBENGINE_CHROMIUM_FLAGS"] = (env.get("QTWEBENGINE_CHROMIUM_FLAGS", "") + " " + shut(self.http.server_port)).strip()
        if self.soft:
            env["QTWEBENGINE_CHROMIUM_FLAGS"] = (env.get("QTWEBENGINE_CHROMIUM_FLAGS", "") + " --disable-gpu").strip()
        if self.bare:
            env.update(LIBGL_ALWAYS_SOFTWARE="1", **({"__EGL_VENDOR_LIBRARY_FILENAMES": str(MESA)} if MESA.exists() else {}))
        with open(self.store.home / "window.log", "a") as log:  # appended to, so a window opened again keeps what the last one said
            self.child = subprocess.Popen([QML, "--apptype", "gui", str(ROOT / "window/Main.qml"), "--", f"{self.origin}/ui/{self.ticket}", str(self.store.home)],
                                          env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, preexec_fn=lambda me=os.getpid(): die_with_parent(me))
        if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):  # it opens where the person keeps it
            threading.Thread(target=home.go_home, args=(self.child.pid, self.store.home / "place.json", 10), daemon=True).start()

    def back(self):
        """The window ended without being asked to. True once it is open again, on the page it was on."""
        code = self.child.returncode
        if code == 3 and not self.bare:  # the card gave the window nowhere to draw: once more, on the processor
            print("hotiron: the graphics card would not give the window anywhere to draw; opening it again without the card", file=sys.stderr)
            self.bare = True
            self.again(BARE)
            return True
        if code in CRASHES and (self.crashed is None or time.time() - self.crashed > 60):  # one that crashes on opening isn't opened for ever
            print(f"hotiron: the window crashed ({signal.Signals(-code).name}); opening it again", file=sys.stderr)
            self.crashed = time.time()
            self.again(CRASHED, soft=self.soft)
            return True
        return False

    def lost(self):
        """Has the page engine lost its drawing context for good, or never had one? Ten times in five seconds: one loss
        it can mend itself."""
        log = self.store.home / "window.log"
        try:
            with open(log, "rb") as f:
                f.seek(self.log_at)
                new = f.read(4 << 20)
            self.log_at += len(new)
            if self.log_at > MOST_LOG:  # the window appends, so it carries on writing at the start
                os.truncate(log, 0); self.log_at = 0
        except OSError:
            return False
        now = time.time()
        self.losses = [t for t in self.losses if now - t < 5] + [now] * len(LOST.findall(new))
        return len(self.losses) >= 10

    def without_the_card(self):
        """The window again, on the same page, with the page engine off the graphics card. The old one closes itself
        first, so the browser writes down a note still being typed; one that won't close in time is ended."""
        print("hotiron: the graphics card lost the page's drawing context, or never gave it one; opening the window again without it", file=sys.stderr)
        self.leave = True
        self.bump()
        try:
            self.child.wait(8)
        except subprocess.TimeoutExpired:
            self.child.terminate()
            try:
                self.child.wait(5)
            except subprocess.TimeoutExpired:
                self.child.kill(); self.child.wait()
        self.again(SOFT)

    def drawn(self):
        """A page that isn't being drawn, by the engine's own log or the window's word, gets the way of drawing not yet tried."""
        lost, blank, self.blank = self.lost(), self.blank, False
        if (lost or blank) and not self.soft:  # read even once off the card, so the log is still kept small
            self.without_the_card()
        elif blank:
            self.stays_blank()

    def stays_blank(self):
        """Off the card already, and the page still draws nothing: there is no other way to draw it, so the person is told,
        outside the window too, since what the window says may not be seen either."""
        print(f"hotiron: {BLANK}", file=sys.stderr)
        self.late = {"id": time.time(), "said": BLANK}
        self.bump()
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run(["notify-send", "-a", "Hotiron", "Hotiron can't draw this page", BLANK], capture_output=True, timeout=5)

    def again(self, said, soft=True):
        """Open the window once more, on the page it was on, with the page engine off the card unless told, and say why."""
        self.leave, self.soft, self.ticket = False, soft, secrets.token_urlsafe(32)
        self.late = {"id": time.time(), "said": said}
        if self.showing:
            self.want(self.showing)
        self.launch()


class Handler(BaseHTTPRequestHandler):
    protocol_version, timeout = "HTTP/1.1", 120

    def log_message(self, *_a):
        pass  # the addresses are secrets

    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass  # a page closed while it was loading something

    def reply(self, status, value):
        body = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def window(self, what, key=None):
        """Is this the window itself? It sends no origin; every page does, so no page can use its address."""
        desk, part = self.server.desk, self.path.split("?")[0].split("/")
        return (self.headers.get_all("Host") == [desk.origin.removeprefix("http://")] and self.headers.get("Origin") is None
                and len(part) == 4 and part[1] == "ui" and part[3] == what and secrets.compare_digest(part[2].encode(), (key or desk.ui).encode()))

    def mine(self):
        """Is the other end of this line the very process this started? Its ticket can be read in its arguments, so the ticket alone proves nothing."""
        end = "%02X%02X%02X%02X:%04X" % (*reversed([int(n) for n in self.client_address[0].split(".")]), self.client_address[1])
        for row in Path("/proc/net/tcp").read_text().splitlines()[1:]:
            f = row.split()
            if f[1] == end and f[2].endswith(":%04X" % self.server.server_port):
                for fd in Path(f"/proc/{self.server.desk.child.pid}/fd").iterdir():
                    try:
                        if os.readlink(fd) == f"socket:[{f[9]}]":
                            return True
                    except OSError:
                        pass  # closed while looking
        return False

    def saver(self):
        """The page asking to save its own notes, or None."""
        host, desk = self.headers.get_all("Host") or [""], self.server.desk
        m = re.fullmatch(r"p\.([0-9a-f]{32})\.localhost:\d+", host[0])
        if m and len(host) == 1 and self.path == "/.hotiron/save" and self.headers.get("Origin") == "http://" + host[0] and m[1] in desk.sites.pages:
            return desk.sites.pages[m[1]][0]
        return None

    def do_GET(self):
        desk = self.server.desk
        try:
            if not self.path.startswith("/"):
                return apps.pass_on(self, desk.sites)
            if desk.ticket and self.window("hello", desk.ticket) and self.mine():
                desk.ticket = ""
                return self.reply(200, {"address": f"{desk.origin}/ui/{desk.ui}"})
            if self.window("state"):
                since = re.search(r"[?&]v=(\d+)", self.path)
                return self.reply(200, desk.wait(int(since[1]) if since else 0))
            desk.eye.answer(self, desk.sites) if desk.eye.asked(self) else desk.sites.answer(self, desk)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except OSError:
            self.close_connection = True

    def for_an_app(self):
        """What only an app shown in a page asks for."""
        try:
            apps.pass_on(self, self.server.desk.sites)
        except OSError:
            self.close_connection = True
    do_HEAD = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = for_an_app

    def do_POST(self):
        if not self.path.startswith("/"):
            return self.for_an_app()
        id, size = self.saver(), self.headers.get("Content-Length", "")
        desk, page = self.server.desk, id is not None
        if not (page or self.window("act")) or not size.isdigit() or int(size) > (MOST_POST if page else MOST_PICTURE * 3 // 2):
            self.close_connection = True
            return self.reply(404, {})
        try:
            ask = json.loads(self.rfile.read(int(size)))
            self.reply(200, desk.save(id, ask) if page else desk.act(ask))
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except Exception as e:
            why = str(e) or type(e).__name__
            self.reply(409 if page else 200, {"state": "pending", "reason": why} if page else {"said": why, "good": False, "failed": True})


def ask(message):
    """Tell the running window something. False when there is none."""
    try:
        with socket.socket(socket.AF_UNIX) as c:
            c.settimeout(3)
            c.connect(str(runtime() / "desk.sock"))
            c.sendall(json.dumps(message).encode() + b"\n")
            return b"ok" in c.recv(100)
    except OSError:
        return False


def settle():
    """After the window has closed: stay for as long as an answer waits at Terminal Delight's door, so that one it turns away is kept."""
    d = Desk.__new__(Desk)
    d.store, d.lock, d.news, d.v, d.handing, d.late = Store(), threading.RLock(), threading.Condition(), 1, set(), None
    while d.store.queued() and not ask({}):  # an open window does this itself
        d.chase()
        time.sleep(3)
    return 0


def alive():
    """Is a window's program running? It holds a lock on this file for as long as it lives, and the system lets go
    of the lock when the program ends, however it ends."""
    fd = claim()
    if fd is None:
        return True
    os.close(fd)
    return False


def claim():
    """The lock only one window's program can hold: its file descriptor, or None while another has it."""
    fd = os.open(runtime() / "desk.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except OSError:
        os.close(fd)
        return None


def die_with_parent(parent):
    """In the window's process, before it starts: go when this program goes. The shell kills this program outright when
    it restarts, and a window left behind shows the list as it was and can't save a note (18 December, 00:34 to morning)."""
    import ctypes
    ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    if os.getppid() != parent:  # gone already, between the fork and here
        os._exit(1)


def show(id=None, patience=90):
    """Bring the window up, on this page if one is named. Returns when the window closes, or at once if it is already there.
    There is one window. While one is running, however slow it is to answer, this asks it again and never starts another."""
    end = time.monotonic() + patience
    while True:
        if ask({"open": id, "focus": True}):
            return 0
        lock = claim()
        if lock is not None:
            break
        if time.monotonic() > end:
            said = "The window is running but has not answered, so no second one was started"
            print(f"hotiron: {said}", file=sys.stderr)
            try:
                subprocess.run(["notify-send", "-a", "Hotiron", "Hotiron is not answering", said], capture_output=True, timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                pass
            return 1
        time.sleep(0.2)
    # The lock is ours for as long as this program lives, so no other window is listening on the address.
    at = runtime() / "desk.sock"
    at.unlink(missing_ok=True)
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(str(at))
    sock.listen(16)
    return Desk().run(sock, id)
