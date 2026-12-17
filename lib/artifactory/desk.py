"""The program behind the window: one per person, alive while the window is.

It serves the window its list and takes what you do there, saves notes into the
files, and hands your answers to the agents. It listens on 127.0.0.1 only. The
window's address holds a secret no page is told; a page's own address can show
what serve.py allows and save that page's own notes, nothing else."""
import hashlib, hmac, json, os, re, secrets, shutil, signal, socket, subprocess, sys, threading, time, tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

from . import links, pages, reading, serve
from .store import Store

ROOT = Path(__file__).resolve().parents[2]
QML = next((q for q in ("/usr/lib/qt6/bin/qml", "/usr/lib64/qt6/bin/qml") if os.path.exists(q)), shutil.which("qml6") or "")
MOST_POST = 8 * 1048576


def runtime():
    d = Path(os.environ.get("XDG_RUNTIME_DIR") or pages.state_home()) / "artifactory"
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def config():
    f = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "artifactory/config.toml"
    try:
        return tomllib.loads(f.read_text())
    except (OSError, tomllib.TOMLDecodeError):
        return {}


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


MARKDOWN_MAY = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src http: https: data:; media-src http: https:; font-src 'self'"


class Desk:
    def __init__(self):
        self.store, self.lock = Store(), threading.RLock()
        self.news = threading.Condition()
        self.v = 1
        self.ui = secrets.token_urlsafe(32)
        self.docs = {}                       # page id -> what the open page was given
        self.wanted = None                   # a page to bring up: [serial, id]
        self.serial, self.changed = 0, {}    # page id -> rewritten since it was drawn
        self.child, self.seen = None, ()
        self.http, self.key = self.listen()
        self.http.daemon_threads, self.http.desk = True, self
        self.origin = f"http://127.0.0.1:{self.http.server_port}"
        self.sites = serve.Sites(self.http.server_port)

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

    def want(self, id):
        self.serial += 1
        self.wanted = [self.serial, id]
        self.bump()

    def pictured(self, rows):
        for r in rows:
            f = self.store.home / f"thumbs/{r['id']}.png"
            r["shot"] = f"{f.as_uri()}?{f.stat().st_mtime_ns}" if f.exists() else ""
        return rows

    def model(self):
        with self.lock:
            return {"v": self.v, "theme": theme(), "counts": self.store.counts(), "piles": {k: self.store.listing(k, most=m) for k, m in (("new", 300), ("sent", 300), ("done", 60))},
                    "wanted": self.wanted, "changed": [i for i, c in self.changed.items() if c], "now": time.time()}

    def wait(self, since):
        end = time.time() + 25
        with self.news:
            while self.v <= since and time.time() < end:
                self.news.wait(end - time.time())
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
            token = hmac.new(self.key, str(path).encode(), hashlib.sha256).hexdigest()[:32]
            url, nonce = self.sites.open(token, id, path), secrets.token_urlsafe(16)
            try:
                notes, concurs, _ = self.store.notes_of(page)
            except ValueError:
                notes, concurs = {}, {}  # the page can be read all the same; saving a note into it says what is wrong
            raw, kind, boot = path.read_bytes(), page["kind"], ""
            if kind == "brief":
                meta = pages.brief_meta(raw.decode("utf-8"))
                save = url.removesuffix(quote(str(path))) + "/.artifactory/save"
                boot = "window.BRIEF_REVIEW=Object.freeze(" + serve.script({"save": save, "document": meta["id"], "revision": meta["revision"]}) + ");"
            elif kind == "kit":
                # The file is the record. Anything older the browser holds would hide it.
                boot = "try{Object.keys(localStorage).forEach(function(k){if(/^(notes|concurs|notes-sync):/.test(k))localStorage.removeItem(k)})}catch(e){}"
            self.docs[id] = {"kind": kind, "base": {"notes": notes, "concurs": concurs}, "at": [nonce, 0],
                             "concurs_kept": kind == "kit" and b"report-concurs" in raw[pages.find_notes_js(raw.decode("latin-1")) or 0:], "error": ""}
            self.changed[id] = False
            own = {"nonce": nonce, "kind": kind, "name": path.name, "theme": theme()}
            # A page built before its notes could bring a passage forward is given that here. One that has it keeps its own.
            forward = "\nup(() => {" + (ROOT / "web/forward.js").read_text() + "\n});" if kind in ("brief", "kit") else ""
            return {"id": id, "kind": kind, "url": url, "boot": boot, "nonce": nonce,
                    "guest": "(function(){const ART=" + serve.script(own) + ";\n" + (ROOT / "web/guest.js").read_text() + forward + "\n})();"}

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
                self.rescue(id, page, after)
                raise ValueError(f"Not saved: {e}. Your notes are kept in {self.store.home}/unsaved")
            doc["base"], doc["error"] = after, ""
            self.settle(id)
        self.bump()

    def rescue(self, id, page, state):
        d = self.store.home / "unsaved"
        d.mkdir(exist_ok=True, mode=0o700)
        (d / f"{id}.json").write_text(json.dumps({"path": page["path"], **state}, ensure_ascii=False, indent=1))

    def settle(self, id):
        """Take in our own write, so it is not mistaken for the agent's."""
        if self.store.look(id):
            self.changed[id] = True
        self.store.recount(id)

    def save(self, id, request):
        with self.lock:
            got = pages.save_brief(Path(self.store.get(id)["path"]), request)
            before = self.store.get(id)
            self.settle(id)
            after = self.store.get(id)
        if (before["notes"], before["unsent"]) != (after["notes"], after["unsent"]):
            self.bump()
        return got

    # ---- answers going out ----
    def send(self, id, state):
        self.pull(id, state)
        if self.docs.get(id, {}).get("kind") == "brief" and isinstance(state, dict):
            # The page saves for itself; nothing goes out until the file holds what is on screen.
            shown, end = set(self.store.keys(state.get("notes") or {}, state.get("concurs") or {})), time.time() + 4
            while True:
                with self.lock:
                    notes, concurs, _ = self.store.notes_of(self.store.get(id))
                if shown <= set(self.store.keys(notes, concurs)):
                    break
                if time.time() > end:
                    raise ValueError("Your last note hasn't reached the file yet, so nothing was sent. If the page was rewritten, press Ctrl+R first")
                time.sleep(0.1)
        with self.lock:
            message, page = self.store.compose(id), self.store.get(id)
            if not message:
                raise ValueError("Nothing new to send. Ctrl+D marks the page done")
            passed = str((state or {}).get("passed") or "").strip()
            text = message["text"] + (f"\n{passed}\n" if passed else "")
            listening = self.store.listening(id)
            number = self.store.send(id, text, message["keys"])
        self.bump()
        who = page["agent"] or "The agent"
        if listening:
            end = time.time() + 5
            while time.time() < end:
                with self.lock:
                    if self.store.one("select state from sends where id=?", number)["state"] == "delivered":
                        return {"said": f"{who} has your notes", "good": True}
                time.sleep(0.1)
        with self.lock:
            if not self.store.hold(number):
                return {"said": f"{who} has your notes", "good": True}
        self.copy(text)
        return {"said": f"{who} isn't listening, so your notes are on the clipboard to paste. It also gets them the next time it checks", "good": False}

    def copy(self, text):
        if shutil.which("wl-copy"):
            subprocess.run(["wl-copy"], input=text, text=True, timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ---- everything the window can ask ----
    def act(self, a):
        do, id = a.get("do"), a.get("id")
        if do == "find":
            q = str(a.get("q", ""))[:200]
            with self.lock:
                return {"rows": self.pictured(self.store.listing(query=q, most=60) if q.strip() else [r for k in ("new", "sent", "done") for r in self.store.listing(k, most=40)])}
        elif do == "open":
            got = self.open(id)
            self.bump()
            return got
        elif do == "pull":
            self.pull(id, a.get("state"))
            return {}
        elif do == "send":
            return self.send(id, a.get("state"))
        elif do in ("done", "back", "forget"):
            with self.lock:
                self.store.forget(id) if do == "forget" else self.store.set_status(id, "done" if do == "done" else "new")
        elif do == "link":
            here = self.sites.file(a["url"])
            what, where = links.follow(here.as_uri() if here else a["url"])
            if what == "sent":
                return {"said": f"Opened in {where}", "good": True}
            with self.lock:
                page = self.store.find(where) or self.store.add(where, status="done")
            return {"show": page["id"]}
        elif do == "browser":
            links.browser(Path(self.store.get(id)["path"]).as_uri())
            return {}
        elif do == "copy":
            with self.lock:
                page = self.store.get(id)
                m = self.store.compose(id)
            self.copy(m["text"] if m else page["path"])
            return {"said": "Notes copied" if m else "Path copied", "good": True}
        else:
            raise ValueError("unknown request")
        self.bump()
        return {}

    # ---- staying current ----
    def tick(self):
        with self.lock:
            f = theme_file()
            now = (self.store.version(), f.stat().st_mtime if f else 0.0)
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
        if self.child and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            who = f"pid:{self.child.pid}"
            for words in (f'hl.dsp.focus({{ window = "{who}" }})',), ("focuswindow", who):
                r = subprocess.run(["hyprctl", "dispatch", *words], capture_output=True, text=True, timeout=3)
                if r.stdout.strip() == "ok":
                    return

    def place(self):
        """No title bar, as on the Strap, and on the upright monitor when there is one: that is where a page is read."""
        if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
            return
        lua = 'if hl.plugin and hl.plugin.hyprbars then hl.window_rule({ match = { title = "^Artifactory$" }, ["hyprbars:no_bar"] = true }) end '
        try:
            mons = json.loads(subprocess.run(["hyprctl", "monitors", "-j"], capture_output=True, text=True, timeout=3).stdout)
            tall = next((m["name"] for m in mons if (m["width"] > m["height"]) == bool(m.get("transform", 0) % 2)), None)
            if tall and len(mons) > 1 and config().get("screen", "tall") == "tall":
                lua += ("if artifactory_rule then artifactory_rule:set_enabled(false) end "
                        f'artifactory_rule = hl.window_rule({{ match = {{ title = "^Artifactory$" }}, monitor = {json.dumps(tall)} }}) '
                        'hl.timer(function() artifactory_rule:set_enabled(false) end, { timeout = 10000, type = "oneshot" })')
            subprocess.run(["hyprctl", "eval", lua], capture_output=True, timeout=3)
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
            pass

    def control(self, sock):
        while True:
            try:
                c, _ = sock.accept()
            except OSError:
                return
            with c:
                try:
                    c.settimeout(3)
                    ask = json.loads(c.makefile().readline(65536))
                    if ask.get("open"):
                        self.want(ask["open"])
                    if ask.get("focus"):
                        self.focus()
                    c.sendall(b'{"ok":true}\n')
                except (OSError, ValueError):
                    pass

    def run(self, sock, first):
        for d in ("thumbs", "browser"):
            (self.store.home / d).mkdir(exist_ok=True, mode=0o700)
        if first:
            self.want(first)
        threading.Thread(target=self.http.serve_forever, daemon=True).start()
        threading.Thread(target=self.control, args=(sock,), daemon=True).start()
        self.place()
        env = {**os.environ, "QT_QUICK_CONTROLS_STYLE": "Basic", "QT_FORCE_STDERR_LOGGING": "1", "QT_WAYLAND_DISABLE_WINDOWDECORATION": "1", "QT_LOGGING_RULES": "qt.webenginecontext=false"}
        log = open(self.store.home / "window.log", "w")
        self.child = subprocess.Popen([QML, "--apptype", "gui", str(ROOT / "window/Main.qml"), "--", f"{self.origin}/ui/{self.ui}", str(self.store.home)],
                                      env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        for s in (signal.SIGTERM, signal.SIGINT):
            signal.signal(s, lambda *_: self.child.terminate())
        self.store.tell_bar()
        while self.child.poll() is None:
            try:
                self.tick()
            except Exception as e:  # the list must keep answering whatever one file does
                print(f"artifactory: {e}", file=sys.stderr)
            time.sleep(0.4)
        sock.close()
        (runtime() / "desk.sock").unlink(missing_ok=True)
        return 0 if self.child.returncode in (0, -signal.SIGTERM) else 1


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

    def window(self, what):
        """Is this the window itself? It sends no origin; every page does, so no page can use its address."""
        desk, part = self.server.desk, self.path.split("?")[0].split("/")
        return (self.headers.get_all("Host") == [desk.origin.removeprefix("http://")] and self.headers.get("Origin") is None
                and len(part) == 4 and part[1] == "ui" and part[3] == what and secrets.compare_digest(part[2].encode(), desk.ui.encode()))

    def saver(self):
        """The page asking to save its own notes, or None."""
        host, desk = self.headers.get_all("Host") or [""], self.server.desk
        m = re.fullmatch(r"p\.([0-9a-f]{32})\.localhost:\d+", host[0])
        if m and len(host) == 1 and self.path == "/.artifactory/save" and self.headers.get("Origin") == "http://" + host[0] and m[1] in desk.sites.pages:
            return desk.sites.pages[m[1]][0]
        return None

    def do_GET(self):
        desk = self.server.desk
        try:
            if self.window("state"):
                since = re.search(r"[?&]v=(\d+)", self.path)
                return self.reply(200, desk.wait(int(since[1]) if since else 0))
            desk.sites.answer(self, desk)
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True
        except OSError:
            self.close_connection = True

    def do_POST(self):
        id, size = self.saver(), self.headers.get("Content-Length", "")
        desk, page = self.server.desk, id is not None
        if not (page or self.window("act")) or not size.isdigit() or int(size) > MOST_POST:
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


def show(id=None):
    """Bring the window up, on this page if one is named. Returns when the window closes, or at once if it is already there."""
    if ask({"open": id, "focus": True}):
        return 0
    sock = socket.socket(socket.AF_UNIX)
    at = runtime() / "desk.sock"
    # Two clicks at once: one becomes the window, the other tells it.
    with reading.review_lock(at):
        if ask({"open": id, "focus": True}):
            return 0
        at.unlink(missing_ok=True)
        sock.bind(str(at))
        sock.listen(8)
    return Desk().run(sock, id)
