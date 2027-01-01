"""The stack: which pages agents have handed over, and where each one stands.

One SQLite file that the window, the bar's count and every agent's command share.
A page is `new` until you answer it, `sent` while its agent has your notes, and
`done` when you say so. Nothing leaves the list by itself."""
import contextlib, fcntl, hashlib, json, os, re, sqlite3, subprocess, threading, time
from pathlib import Path

from . import doors, pages

SCHEMA = """
create table if not exists pages (
  id integer primary key, path text unique not null, title text not null default '', kind text not null default '',
  ask text not null default '', agent text not null default '', session text not null default '',
  pane text not null default '', window text not null default '', project text not null default '',
  folder text not null default '', status text not null default 'new' check (status in ('new','sent','done')),
  added real not null, changed real not null, opened real, sent real, done real,
  authored text not null default '', stamp text not null default '', sent_notes text not null default '[]',
  notes integer not null default 0, unsent integer not null default 0,
  seat text not null default '', pid integer not null default 0, pid_started text not null default '', later real,
  label_was text);  -- the page's label before it was marked done, put back if that is undone
create table if not exists sends (
  id integer primary key, page integer not null, text text not null, made real not null,
  state text not null default 'waiting', via text not null default '', at real,  -- waiting, queued at a door, held for the agent's next look, delivered, or carried (along with a later send, named in via, with how it was held after a colon)
  dest text not null default '');  -- who it is for, as the page said when it was sent
create table if not exists listeners (page integer primary key, pid integer not null, started text not null, beat real not null);
create table if not exists attention (page integer not null, part text not null, title text not null default '', words integer not null default 0,
  seen integer not null default 0, wrote integer not null default 0, at real not null, primary key (page, part));
-- Asked every moment by every waiting agent and every card: which answers a page has, and which are still on their way.
create index if not exists sends_by_page on sends(page, state);
create index if not exists sends_by_state on sends(state);
create virtual table if not exists words using fts5(title, ask, project, body, path, tokenize='unicode61 remove_diacritics 2');
"""


# A card's title, the person's rule: the first words of the title, cut at the first punctuation, three words at most,
# and never ending on a little word. "Hero Hype, the metal cut: round two" is "Hero Hype". The full title stays everywhere else.
CUT = re.compile(r"[,:;.!?()\[\]{}|/·•…]|\s[-–—]\s|[–—]")
LITTLE = {"a", "an", "and", "as", "at", "but", "by", "for", "from", "in", "into", "is", "it", "of", "on", "or", "the", "to", "with", "what", "how", "why", "when"}


def short_title(title, most=3):
    words = CUT.split(title.strip().strip("\"'“”‘’«»"), 1)[0].replace("“", "").replace("”", "").replace('"', "").split()[:most]
    while len(words) > 1 and words[-1].lower() in LITTLE:
        words.pop()
    return " ".join(words) or title.strip()


# The pile a page is on. Pinned pages wait for the person's full attention, out of the line of the ones that need a look.
PILES = ("new", "sent", "later", "done")
# A page is in flight only while its agent has the notes. Notes a door refused are still the person's to deal with.
HELD = "exists(select 1 from sends x where x.page=p.id and x.state='held')"
PILE = f"case when p.later is not null and p.status<>'done' then 'later' when p.status='sent' and {HELD} then 'new' else p.status end"


# The answers a send took along, by that send's id twice over, and how each was held before. An earlier version wrote the id alone.
ALONG = "state='carried' and (via=? or via like ?)"
WAS = "case when instr(via,':') then substr(via,instr(via,':')+1) else 'unsure:'||via end"


def started(pid):
    """When this process began, so a reused number is not taken for it."""
    try:
        field = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return "" if field[0] in "ZTt" else field[19]  # ended or stopped: not running either way
    except (OSError, IndexError):
        return ""


def repository(folder):
    """The top of the git repository a folder is in, or None."""
    try:
        top = subprocess.run(["git", "-C", str(folder), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=3)
        if top.returncode == 0 and os.path.isdir(top.stdout.strip()):
            return top.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def project_of(path):
    top = repository(path.parent)
    return Path(top).name if top else path.parent.name


# Where a page's answers go, as an agent adding it leaves it: every field, empty when that agent doesn't have it.
WHO = {"agent": "", "session": "", "pane": "", "window": "", "seat": "", "pid": 0, "pid_started": ""}


def whoami(env=os.environ):
    """The agent running this command, as far as its own environment says."""
    agent = env.get("HOTIRON_AGENT") or ("Claude" if env.get("CLAUDECODE") else
            "Codex" if any(k.startswith("CODEX_") for k in env) else "Gemini" if env.get("GEMINI_CLI") else
            "OpenCode" if env.get("OPENCODE") else "")
    return {"agent": agent, "session": env.get("CLAUDE_CODE_SESSION_ID") or env.get("CODEX_THREAD_ID") or "",
            "pane": env.get("TD_PANE_ID") or "", "window": env.get("TD_SESSION") or "", "seat": json.dumps(doors.seat(env)) if doors.seat(env) else ""}


def one_line(words):
    """A page's own words in what its agent reads: on one line and without hidden characters, so they can't pass for a line of the person's."""
    return " ".join("".join(c if c.isprintable() else " " for c in str(words)).split())


def when():
    """The time on a page's label: UTC to the minute, as a note's own time is."""
    return time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())


def note_key(nid, n):
    return hashlib.sha256(f"{nid}\n{n.get('ts') or ''}\n{n['text']}".encode()).hexdigest()[:16]


# What a card shows of its page.
CARD = f"p.id,p.path,p.title,p.kind,p.ask,p.agent,p.project,{PILE} as status,p.added,p.changed,p.opened,p.sent,p.done,p.notes,p.unsent,{HELD} as held"
LOOK_LATE = 86400  # seconds notes kept after a wake nobody read are still looked for in that agent's conversation


class Store:
    def __init__(self, home=None):
        self.home = Path(home or pages.state_home())
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.own = threading.local()
        self.db.execute("pragma journal_mode=wal")
        self.db.executescript(SCHEMA)
        self.catch_up()

    @property
    def db(self):
        """This thread's own connection. Two threads on one connection share its prepared statements, so a count read
        by both at once comes back short: the window showed 0 need you while three did."""
        db = getattr(self.own, "db", None)
        if db is None:
            db = self.own.db = sqlite3.connect(self.home / "stack.db", timeout=30, isolation_level=None)
            db.row_factory = sqlite3.Row
            db.execute("pragma synchronous=normal")  # a power cut may take the last moment, never the list
        return db

    def catch_up(self):
        """A list made by an earlier version gets what was added since."""
        have = {r[1] for r in self.db.execute("pragma table_info(pages)")}
        for name, kind in (("seat", "text not null default ''"), ("pid", "integer not null default 0"), ("pid_started", "text not null default ''"), ("later", "real"), ("label_was", "text"), ("apps", "text not null default ''"), ("apps_ok", "text not null default ''")):
            if name not in have:
                try:
                    self.db.execute(f"alter table pages add column {name} {kind}")
                except sqlite3.OperationalError as e:
                    if "duplicate" not in str(e):
                        raise  # another command added it in the same instant
        if "check (state" in self.one("select sql from sqlite_master where name='sends'")["sql"]:
            self.db.execute("begin immediate")
            if "check (state" in self.one("select sql from sqlite_master where name='sends'")["sql"]:
                self.db.execute("alter table sends rename to sends_before")
                self.db.execute("create table sends (id integer primary key, page integer not null, text text not null, made real not null, state text not null default 'waiting', via text not null default '', at real)")
                self.db.execute("insert into sends select id,page,text,made,state,via,at from sends_before")
                self.db.execute("drop table sends_before")
            self.db.execute("commit")
        if "dest" not in {r[1] for r in self.db.execute("pragma table_info(sends)")}:
            try:
                self.db.execute("alter table sends add column dest text not null default ''")
            except sqlite3.OperationalError as e:
                if "duplicate" not in str(e):
                    raise
        # An earlier version could keep a send and leave behind the earlier answers it had taken along.
        left = "state='carried' and exists(select 1 from sends p where p.id=cast(sends.via as integer) and p.state='held')"
        if self.one(f"select 1 from sends where {left}"):
            self.db.execute(f"update sends set state='held',via='unsure:'||cast(via as integer) where {left}")

    def version(self):
        return self.db.execute("pragma data_version").fetchone()[0]

    def one(self, sql, *args):
        row = self.db.execute(sql, args).fetchone()
        return dict(row) if row else None

    def get(self, id):
        return self.one("select * from pages where id=?", id)

    def find(self, path):
        return self.one("select * from pages where path=?", str(Path(path).resolve()))

    @contextlib.contextmanager
    def together(self):
        """Several writes as one: all of them, or none when something stops this program partway."""
        self.db.execute("begin immediate")
        try:
            yield
            self.db.execute("commit")
        except BaseException:
            self.db.execute("rollback")
            raise

    def update(self, id, **kv):
        self.db.execute(f"update pages set {','.join(k + '=?' for k in kv)} where id=?", (*kv.values(), id))

    # ---- notes, wherever this kind of page keeps them ----
    def markdown_file(self, path):
        return self.home / "markdown" / (hashlib.sha256(str(path).encode()).hexdigest()[:24] + ".json")

    def notes_of(self, page):
        """(notes, concurs, anchors) as saved. Raises when the page can't be read."""
        path = Path(page["path"])
        if page["kind"] == "markdown":
            f = self.markdown_file(path)
            d = json.loads(f.read_text()) if f.exists() else {}
            return d.get("notes") or {}, {}, d.get("anchors") or []
        notes, concurs = pages.read_notes(path.read_bytes())
        return notes or {}, concurs, []

    @contextlib.contextmanager
    def sidecar(self, path):
        """A Markdown page's notes file, read, changed and put back whole while no other program can: the window
        saving a note and an agent's `hotiron news` relabelling the page both write it."""
        f = self.markdown_file(path)
        f.parent.mkdir(exist_ok=True, mode=0o700)
        with open(f.with_suffix(".lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            d = json.loads(f.read_text()) if f.exists() else {"path": str(path), "notes": {}}
            before = json.dumps(d, sort_keys=True)
            yield d
            if json.dumps(d, sort_keys=True) != before:
                tmp = f.with_suffix(f".{os.getpid()}.{threading.get_ident()}")
                tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
                os.replace(tmp, f)

    def save_markdown(self, path, edits, anchors):
        with self.sidecar(path) as d:
            notes = d.setdefault("notes", {})
            for e in edits:
                if e["op"] == "add":
                    notes.setdefault(e["nid"], []).append({k: e[k] for k in ("text", "title", "ts") if k in e})
                elif e["op"] == "delete":
                    notes[e["nid"]] = [n for n in notes.get(e["nid"], []) if (n["text"], n.get("ts")) != (e["text"], e.get("ts"))]
                    if not notes[e["nid"]]:
                        del notes[e["nid"]]
            # Where each noted passage stood, so a note still names its line when the window is shut.
            was = {a["nid"]: a for a in d.get("anchors") or []}
            was.update({a["nid"]: a for a in anchors})
            d["anchors"] = [a for n, a in was.items() if n in notes]

    def label_of(self, page):
        """What the person last did with this page, as the page itself carries it. None when it says nothing."""
        path = Path(page["path"])
        if page["kind"] == "markdown":
            f = self.markdown_file(path)
            return (json.loads(f.read_text()) if f.exists() else {}).get("label")
        return pages.read_label(path.read_bytes())

    def label(self, page, text):
        """Write the label into the page, or beside it for Markdown, as its notes are. None takes it off."""
        path = Path(page["path"])
        if page["kind"] != "markdown":
            return pages.label(path, text, page["kind"] == "plain")
        if text is None and not self.markdown_file(path).exists():
            return
        with self.sidecar(path) as d:
            d.pop("label", None) if text is None else d.update(label=text)

    @staticmethod
    def keys(notes, concurs):
        return [note_key(k, n) for k, v in notes.items() for n in v] + [note_key(k, {"text": "concur", "ts": v}) for k, v in concurs.items()]

    def recount(self, id):
        page = self.get(id)
        notes, concurs, _ = self.notes_of(page)
        seen = set(json.loads(page["sent_notes"]))
        keys = self.keys(notes, concurs)
        self.update(id, notes=len(keys), unsent=sum(k not in seen for k in keys))

    # ---- pages coming in ----
    def look(self, id):
        """Read the file again if it changed. True when the page itself is different."""
        page = self.get(id)
        path = Path(page["path"])
        try:
            st = path.stat()
            stamp = f"{st.st_ino} {st.st_size} {st.st_mtime_ns}"
            if stamp == page["stamp"]:
                return False
            if st.st_size > pages.MOST_BYTES:
                raise ValueError("over 64 MB")
            raw = path.read_bytes()
        except (OSError, ValueError):
            return False
        title, words = pages.title_and_words(path, raw)
        mark = pages.authored(raw)
        kind = pages.kind_of(path, raw)
        with self.together():  # the stamp says the words were taken in, so neither is written without the other
            self.update(id, title=title, kind=kind, stamp=stamp, authored=mark)
            self.db.execute("delete from words where rowid=?", (id,))
            self.db.execute("insert into words(rowid,title,ask,project,body,path) values(?,?,?,?,?,?)",
                            (id, title, page["ask"], page["project"], words, str(path)))
        try:
            self.recount(id)
        except ValueError:
            pass
        return bool(page["authored"]) and mark != page["authored"]

    def add(self, path, ask=None, who=None, follows=None, status="new", known=False, apps=None):
        """Put a page in the stack. `known`: its agent has the notes already on it, so only later ones are news."""
        path = Path(path).expanduser().resolve()
        if not path.is_file():
            raise ValueError(f"{path}: no such file")
        if path.suffix.lower() not in pages.HTML | pages.MARKDOWN:
            raise ValueError(f"{path.name}: Hotiron takes HTML and Markdown pages")
        now, page = time.time(), self.find(path)
        # Whoever adds a page is where its answers go, all of them: a field the new agent doesn't have is emptied,
        # so the last agent's window or session can't take the person's next notes.
        who = {**WHO, **{k: v for k, v in who.items() if v}} if who is not None else {}
        if page is None:
            cur = self.db.execute("insert into pages(path,project,folder,added,changed,status,done) values(?,?,?,?,?,?,?) on conflict(path) do nothing",
                                  (str(path), project_of(path), str(path.parent), now, now, status, now if status == "done" else None))
            if not cur.rowcount:  # the person opened it in the moment its agent handed it over: it is that one
                page = self.find(path)
        if page is None:
            id = cur.lastrowid
        else:
            id = page["id"]
            if status == "new":
                self.update(id, status="new", changed=now, done=None)
        if ask is not None:
            who["ask"] = " ".join(ask.split())[:400]
        if apps is not None:
            who["apps"] = json.dumps(apps)
        if who:
            self.update(id, **who)
        self.update(id, stamp="")
        self.look(id)
        if page is None and known:
            try:
                notes, concurs, _ = self.notes_of(self.get(id))
                self.update(id, sent_notes=json.dumps(self.keys(notes, concurs)), unsent=0)
            except ValueError:
                pass  # its notes can't be read, so none are known; the page itself can still be
        if follows:
            old = self.find(follows)
            if old and old["id"] != id:
                if old["later"] and old["status"] != "done":
                    self.update(id, later=old["later"])  # still the piece of work they pinned
                self.set_status(old["id"], "done")
        return self.get(id)

    def set_status(self, id, status):
        now = time.time()
        self.update(id, status=status, later=None, done=now if status == "done" else None)

    def pin(self, id):
        """Put aside for the person's full attention. It stays there, whatever its agent does, until they take it up."""
        page = self.get(id)
        status = "new" if not page or page["status"] == "done" else page["status"]  # in flight stays in flight
        self.update(id, status=status, done=None, later=time.time())

    def forget(self, id):
        """Off the list. The file stays where it is."""
        with self.together():
            for sql in ("delete from pages where id=?", "delete from words where rowid=?", "delete from sends where page=?", "delete from listeners where page=?", "delete from attention where page=?"):
                self.db.execute(sql, (id,))

    def listing(self, tab="new", query="", most=300):
        cols = CARD
        terms = re.findall(r"\w+", query)
        if terms:
            match = " ".join(f'"{t}"*' for t in terms)
            rows = self.db.execute(f"select {cols}, snippet(words,3,'','','…',14) as found from words w join pages p on p.id=w.rowid "
                                   "where words match ? order by (p.status='done'), bm25(words,8,4,3,1,2) limit ?", (match, most))
        else:
            order = {"new": "p.changed", "sent": "p.sent", "later": "p.later", "done": "p.done"}[tab]
            rows = self.db.execute(f"select {cols} from pages p where {PILE}=? order by {order} desc limit ?", (tab, most))
        return [dict(r) for r in rows]

    def files(self):
        """Every page's id and where its file is: the ones still to deal with first, then the newest."""
        return [list(r) for r in self.db.execute("select id,path from pages order by (status='done'), changed desc")]

    def cards(self, ids):
        """These pages, in this order, as a pile lists them."""
        got = {r["id"]: dict(r) for r in self.db.execute(f"select {CARD} from pages p where p.id in ({','.join('?' * len(ids))})", ids)}
        return [got[i] for i in ids if i in got]

    def card(self, id):
        """One page as a pile lists it, whichever pile it is on and however far down."""
        return self.one(f"select {CARD} from pages p where p.id=?", id)

    def counts(self):
        got = {r[0]: r[1] for r in self.db.execute(f"select {PILE},count(*) from pages p group by 1")}
        return {k: got.get(k, 0) for k in PILES}

    def tell_bar(self):
        """The number the bar shows, in a file it can watch without opening the list."""
        text = json.dumps({"waiting": self.counts()["new"]}) + "\n"
        f = self.home / "bar.json"
        if not f.exists() or f.read_text() != text:
            tmp = f.with_suffix(f".{os.getpid()}")
            tmp.write_text(text)
            os.replace(tmp, f)

    # ---- answers going out ----
    def compose(self, id, every=False):
        """The message for the agent: what you wrote since the last send, or every note. None when there is nothing."""
        page = self.get(id)
        notes, concurs, anchors = self.notes_of(page)
        seen, keys, lines = set() if every else set(json.loads(page["sent_notes"])), [], []
        titles = {a["nid"]: a for a in anchors}
        for nid in dict.fromkeys([*notes, *concurs]):
            fresh = [n for n in notes.get(nid, []) if note_key(nid, n) not in seen]
            stamp_key = note_key(nid, {"text": "concur", "ts": concurs[nid]}) if nid in concurs else None
            agreed = stamp_key is not None and stamp_key not in seen
            if not fresh and not agreed:
                continue
            keys += [note_key(nid, n) for n in fresh] + ([stamp_key] if agreed else [])
            title = next((n["title"] for n in fresh if n.get("title")), (titles.get(nid) or {}).get("title") or "")
            line = (titles.get(nid) or {}).get("line")
            lines.append(f"[{'L' + str(line) if line else one_line(nid)}] {one_line(title)}".rstrip() + ("  ✓ concur" if agreed else ""))
            lines += ["  · " + "\n    ".join(n["text"].splitlines()) for n in fresh]  # every kind of line end, so a note's own lines stay under it
            lines.append("")
        if not keys:
            return None
        older = 0 if every else len(seen & set(self.keys(notes, concurs)))
        where = "the line in that file where the passage starts" if page["kind"] == "markdown" else "an element id in that file"
        head = [f"NOTES — {page['path']}", f"{len(keys)} {'in all' if every else 'new'}. Each [anchor] is {where}."]
        if older:
            head.append(f"Only what was added since the last send. The earlier ones ({older}) haven't changed, so carry on with them and take this on top.")
        head.append("")
        return {"text": "\n".join(head + lines).rstrip() + "\n", "keys": keys}

    def send(self, id, text, keys):
        page = self.get(id)
        dest = json.dumps({k: page[k] for k in ("title", "path", "agent", "session", "window", "pane", "seat", "pid", "pid_started")})
        cur = self.db.execute("insert into sends(page,text,made,dest) values(?,?,?,?)", (id, text, time.time(), dest))
        self.update(id, status="sent", sent=time.time(), done=None, later=None,
                    sent_notes=json.dumps(sorted(set(json.loads(page["sent_notes"])) | set(keys))), unsent=0)
        return cur.lastrowid

    def listen(self, id):
        pid = os.getpid()
        self.db.execute("insert into listeners values(?,?,?,?) on conflict(page) do update set pid=excluded.pid,started=excluded.started,beat=excluded.beat",
                        (id, pid, started(pid), time.time()))

    def listening(self, id):
        row = self.one("select * from listeners where page=?", id)
        return bool(row and row["started"] and started(row["pid"]) == row["started"])

    def take(self, id, via, hand, by=None):
        """Hand over every answer waiting for this page, once. It counts as delivered only when `hand` has written it out.
        `by` is the agent taking them, where that need not be the one that made the page."""
        if not self.one("select 1 from sends where page=? and state in ('waiting','held')", id):
            return 0  # asked every moment by every waiting agent, so it must not write
        for r in self.unread(time.time() - LOOK_LATE, id):  # the agent woken for these may have read them, with no window open to see it
            self.caught_up(r)
        with self.together():
            rows = [dict(r) for r in self.db.execute("select id,text,state,via from sends where page=? and state in ('waiting','held') order by id", (id,))]
            if rows:
                hand([("(These may have reached you once already.)\n" if r["state"] == "held" and (r["via"].startswith(("unsure", "{"))) else "") + r["text"] for r in rows])
            for r in rows:
                self.db.execute("update sends set state='delivered',via=?,at=? where id=?", (via, time.time(), r["id"]))
        if rows:
            self.taken(id, [r["id"] for r in rows], by)
        return len(rows)

    def about(self, page, sends):
        """Whether the page's label is about one of these answers: it is about the newest one that wrote these words.
        Words no answer is known to have written, as an earlier version left them, are about these unless another is on its way."""
        was = self.label_of(page) or ""
        row = self.one("select id from sends where page=? and json_extract(nullif(dest,''),'$.label')=? order by id desc", page["id"], was)
        if row:
            return row["id"] in sends
        return was.startswith(("queued for ", "kept for ")) and all(r["id"] in sends for r in self.queued() if r["page"] == page["id"])

    def taken(self, id, sends, by=None):
        """A page that said these notes were queued for its agent now says they were sent. A label that can't be written
        never undoes a delivery."""
        try:
            page = self.get(id)
            was = self.label_of(page) or ""
            if self.about(page, sends):
                if was.startswith("queued for "):
                    self.label(page, "sent to " + was.removeprefix("queued for "))
                elif was.startswith("kept for "):  # it said nobody had read them, and now somebody has
                    self.label(page, f"sent to {by or page['agent'] or 'the agent'}, {when()}")
        except (OSError, ValueError):
            pass

    def untaken(self):
        """Pages with an answer nobody took, and the ones left when the window closed while sending."""
        return [dict(r) for r in self.db.execute("select distinct p.* from pages p join sends x on x.page=p.id "
                                                 "where x.state='held' or x.state='waiting' and x.made<?", (time.time() - 10,))]

    def move(self, send_id, old, new, via=None):
        """One step for one answer. False when somebody else moved it first."""
        return self.db.execute("update sends set state=?,at=?,via=coalesce(?,via) where id=? and state=?", (new, time.time(), via, send_id, old)).rowcount == 1

    def carry(self, send_id, via):
        """An answer sets out for its agent and takes along every earlier one that never arrived, before a word of them
        goes anywhere, so nobody else is handed them meanwhile. False when somebody took the answer first."""
        with self.together():
            moved = self.move(send_id, "waiting", "queued", via=via)
            if moved:
                self.db.execute("update sends set state='carried',via=?||via where state='held' and page=(select page from sends where id=?)", (f"{send_id}:", send_id))
        return moved

    def carried(self, send_id):
        """The earlier answers this one took along, oldest first, each with how it was held."""
        return [dict(r) for r in self.db.execute(f"select id,text,{WAS} as via from sends where {ALONG} order by id", (str(send_id), f"{send_id}:%"))]

    def keep(self, send_id, via=None, unsure=False):
        """An answer that didn't arrive is kept, and with it, in the same step, the earlier ones it took along: as they
        were, or, when the agent may have had them after all, as possible repeats. False when somebody moved it first."""
        with self.together():
            moved = self.move(send_id, "queued", "held", via=via)
            if moved:
                self.db.execute(f"update sends set state='held',via={'?' if unsure else WAS} where {ALONG}", (*([f"unsure:{send_id}"] if unsure else []), str(send_id), f"{send_id}:%"))
        return moved

    def read_late(self, send_id):
        """A kept answer reached its agent after all, and so did the earlier ones that were kept with it."""
        with self.together():
            moved = self.move(send_id, "held", "delivered")
            if moved:
                self.db.execute("update sends set state='carried',via=? where state='held' and via=?", (str(send_id), f"unsure:{send_id}"))
        return moved

    def caught_up(self, r, got=None):
        """A kept send, if the agent opened for it has read it after all: it and what it carried count as delivered, and the
        page says who read them. True when that is so."""
        from . import wake  # which reads what this file keeps
        w, dest = json.loads(r["via"]), json.loads(r["dest"] or "{}")
        got = got or wake.has(w, r["made"])
        if not got:
            return False
        self.follow_copy(r["page"], w, got)
        if self.read_late(r["id"]):
            try:
                page = self.get(r["page"])
                if page and self.about(page, [r["id"]]):
                    self.relabel(page, f"sent to {wake.reader(w, dest.get('agent'))}, read late, {when()}", r["id"])
            except (OSError, ValueError):
                pass  # a label that can't be written never undoes a delivery
        return True

    def follow_copy(self, id, w, got):
        """A copy that has the notes has the page from here on: later notes, and "Go to the agent", are for it."""
        if w.get("copy"):
            self.update(id, session=Path(got).stem[-36:], pane="", seat="", pid=0, pid_started="")

    def relabel(self, page, text, number=None):
        """Write the label into the page, and on the send it is about."""
        self.label(page, text)
        self.look(page["id"])  # our own write, taken in: the page itself is the same
        if number:
            self.db.execute("update sends set dest=json_set(coalesce(nullif(dest,''),'{}'),'$.label',?) where id=?", (text, number))

    def queued(self):
        return [dict(r) for r in self.db.execute("select id,page,text,via,made,dest,state from sends where state='queued'")]

    def held(self, id):
        """What was sent about this page and never arrived, oldest first."""
        return [dict(r) for r in self.db.execute("select id,text,via from sends where page=? and state='held' order by id", (id,))]

    def waking(self, transcript):
        """A send is waiting for this conversation to wake with its notes."""
        return bool(self.one("select 1 from sends where state='queued' and via like '{%' and json_extract(via, '$.transcript')=?", transcript))

    def unread(self, since, page=None):
        """Sends kept, since then, because a woken or new agent didn't read them in time: still looked for."""
        return [dict(r) for r in self.db.execute("select id,page,text,via,made,dest,state from sends where state='held' and via like '{%' and at>? and page=coalesce(?,page)", (since, page))]

    def kept(self, id):
        return "\n".join(r["text"] for r in self.held(id))

    # ---- where the person's time went ----
    def attend(self, id, parts):
        """Seconds a passage was on screen while they were there, and seconds they spent writing on it."""
        for part, p in parts.items():
            self.db.execute("insert into attention values(?,?,?,?,?,?,?) on conflict(page,part) do update set title=excluded.title, words=case when excluded.words > 0 then excluded.words else words end, "
                            "seen=seen+excluded.seen, wrote=wrote+excluded.wrote, at=excluded.at",
                            (id, str(part)[:200], str(p.get("title") or "")[:200], int(p.get("words") or 0), max(0, min(3600, int(p.get("seen") or 0))), max(0, min(3600, int(p.get("wrote") or 0))), time.time()))

    def attention(self, id):
        return [dict(r) for r in self.db.execute("select * from attention where page=? order by seen desc", (id,))]
