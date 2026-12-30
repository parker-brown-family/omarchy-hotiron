"""What a page is, and how a reader's notes are written into it.

Four kinds of page:
  brief     built by the briefing skill; its own script saves through serve.py
  kit       carries the notes kit but no save service of its own; we save for it
  plain     any other HTML; Hotiron draws the notes layer and adds the islands
  markdown  notes are kept beside Hotiron's list, never in the file

Writing follows notes format 1 (agent-skills, decision-brief/fixtures/notes-format):
at most three regions of the file change, and every other byte is carried over.
The fixtures in tests/notes-format hold this file to it."""
import ctypes, errno, functools, hashlib, json, os, re, time
from datetime import datetime, timezone
from html import escape, unescape
from pathlib import Path

from . import brief_format as fmt
from . import reading

MARKDOWN = {".md", ".markdown", ".mdown"}
HTML = {".html", ".htm", ".xhtml"}
MOST_BYTES = 64 * 1048576


class Refused(ValueError):
    """Nothing was written, and the message says why."""
    def __init__(self, kind, detail=""):
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


# ---- finding the islands -----------------------------------------------------
# Markers are found in a latin-1 view, where a string offset is a byte offset.

# A page is not trusted, so everything here reads it once through: no page can be written that holds the list up.

MARK = re.compile(r"<!--|</body\s*>|<(script|style|textarea|title|xmp|iframe|noembed|noframes)(?=[\s/>])", re.I)
VALUE = re.compile(r""">|=\s*(["']?)""")
BARE = re.compile(r"[^\s>]*")
MIRROR = "<!--\nREADER NOTES —".encode().decode("latin-1")


def tag_end(s, at):
    """Where the tag being read at `at` ends, as a browser finds it: a > inside a quoted value isn't the end. -1 when it never does."""
    while m := VALUE.search(s, at):
        if m[0] == ">":
            return m.end()
        at = s.find(m[1], m.end()) + 1 if m[1] else BARE.match(s, m.end()).end()
        if not at:
            break
    return -1


@functools.lru_cache(maxsize=2)
def scan(s):
    """The scripts, the copy of the notes and the end of the body, as a browser finds them: never inside a script's text or a comment."""
    scripts, mirror, body, at = [], None, None, 0
    while m := MARK.search(s, at):
        at = m.end()
        if m[0] == "<!--":
            end = s.find("-->", m.start() + 4)
            at = end + 3 if end >= 0 else len(s)
            if s.startswith(MIRROR, m.start()):
                mirror = (m.start(), at if end >= 0 else None)
        elif not m[1]:
            body = m.start()
        else:
            at = tag_end(s, at)
            if at < 0:
                break
            end = re.compile("</" + m[1] + r"(?=[\s/>])", re.I).search(s, at)
            close = s.find(">", end.start()) + 1 if end else 0
            if not close:
                break
            if m[1].lower() == "script":
                scripts.append({"tag": s[m.start():at], "at": m.start(), "start": at, "end": end.start(), "close": close})
            at = close
    return scripts, mirror, body


def find_island(s, name):
    return next((i for i in scan(s)[0] if attr(i["tag"], "id") == name), None)


def find_notes_js(s):
    """Where the page's own notes script starts, or None when it has none."""
    low = s.lower()
    at = s.find("function tag()", max(0, low.find("<script")))
    while at >= 0:
        start, end = low.rfind("<script", 0, at), low.find("</script", at)
        if start < 0 or end < 0:
            return None
        if "reader notes" in s[start:end]:
            return start
        at = s.find("function tag()", end)
    return None


def attr(tag, name):
    m = re.search(r"""\s%s\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""" % name, tag, re.I)
    return next((g for g in m.groups() if g is not None), None) if m else None


def set_attr(tag, name, value):
    found = re.compile(r"""(\s%s\s*=\s*)(?:"[^"]*"|'[^']*'|[^\s"'>]+)""" % name, re.I)
    if found.search(tag):
        return found.sub(lambda m: f'{m[1]}"{value}"', tag, count=1)
    return f'{tag.removesuffix(">").rstrip()} {name}="{value}">'


def says_utf8(raw):
    return raw.startswith(b"\xef\xbb\xbf") or bool(re.search(rb"""<meta\b[^>]*charset\s*=\s*["']?\s*utf-?8""", raw[:8192], re.I))


def island_json(value, ascii=False):
    # JSON.stringify(value, null, 1), which writes an empty list or map closed up.
    # A page that doesn't say it is UTF-8 may be read as something else, so there every letter is spelled in ASCII.
    return json.dumps(value, ensure_ascii=ascii, indent=1).replace("</", "<\\/").replace("<!", "\\u003c!")


def comment_safe(text):
    return text.replace("--!>", "--! >").replace("-->", "-- >")


def _parse(raw, isl, kind):
    text = raw[isl["start"]:isl["end"]].decode("utf-8", "replace").strip()
    try:
        value = json.loads(text or "{}")
    except ValueError as e:
        raise Refused("Unreadable", f"the page's {kind} block is not readable ({e})")
    if kind == "notes":
        ok = isinstance(value, dict) and all(isinstance(v, list) and all(
            isinstance(n, dict) and isinstance(n.get("text"), str) for n in v) for v in value.values())
    else:
        ok = isinstance(value, dict) and all(isinstance(v, str) for v in value.values())
    if not ok:
        raise Refused("Unreadable", f"the page's {kind} block has a shape this version does not know")
    return value


def read_notes(raw):
    """(notes, concurs) as the file holds them. notes is None when it has no block for them."""
    s = raw.decode("latin-1")
    n, c = find_island(s, "report-notes"), find_island(s, "report-concurs")
    return (_parse(raw, n, "notes") if n else None), (_parse(raw, c, "concurs") if c else {})


# ---- the map an agent is handed ------------------------------------------------

def build_map(label, notes, anchors, concurs):
    """The mirror comment's text, exactly as notes.js writes it."""
    count, cc = sum(len(v) for v in notes.values()), len(concurs)
    out = [f"NOTES — {label}",
           f"{count} notes on {len(notes)} elements" + (f" · {cc} concur{'' if cc == 1 else 's'}" if cc else "") + ".",
           "Each [anchor] is an element id in that file — search it to find the passage.", ""]
    for a in anchors:
        mine, agreed = notes.get(a["nid"]) or [], bool(concurs.get(a["nid"]))
        if not mine and not agreed:
            continue
        out.append(f"[{a['nid']}] {a['title']}" + ("  ✓ concur" if agreed else ""))
        out += ["  · " + re.sub(r"\n+", " ", n["text"]) for n in mine]
        out.append("")
    return "\n".join(out)


# ---- writing ---------------------------------------------------------------------

def plan(raw, edits, anchors, label, concurs_kept, rev, path=""):
    """The file's new bytes. Refuses rather than guess; changes nothing outside its regions."""
    if re.search(r"(^|/)_[^/]*$", path):
        raise Refused("BuildInput", "a name starting with _ is a part other pages are built from")
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        raise Refused("Encoding", "the page is in UTF-16, which notes can't be written into")
    s, plain_letters = raw.decode("latin-1"), not says_utf8(raw)
    isl = find_island(s, "report-notes")
    if not isl:
        raise Refused("NoIsland", "the page has no block for notes")
    js = find_notes_js(s)
    if js is not None and isl["at"] > js:
        raise Refused("IslandAfterScript", "the page reads its notes before the block that holds them")
    version = attr(isl["tag"], "data-format")
    if version not in (None, "1"):
        raise Refused("UnknownFormat", f"the page's notes are in format {version}; this reads format 1")
    stamped = version == "1"
    notes, cis = _parse(raw, isl, "notes"), find_island(s, "report-concurs")
    concurs = _parse(raw, cis, "concurs") if cis and concurs_kept else {}
    known = {a["nid"] for a in anchors}
    for e in edits:
        nid = e["nid"]
        if e["op"] == "add":
            if nid not in known:
                raise Refused("AnchorGone", f"the passage {nid} is no longer on the page")
            notes.setdefault(nid, []).append({k: e[k] for k in ("text", "title", "ts") if k in e})
        elif e["op"] == "delete":
            mine = notes.get(nid, [])
            hit = next((i for i, n in enumerate(mine) if n["text"] == e["text"] and (not e.get("ts") or n.get("ts") == e["ts"])), None)
            if hit is not None:
                del mine[hit]
            if nid in notes and not notes[nid]:
                del notes[nid]
        elif not concurs_kept:
            raise Refused("ConcursUnsupported", "this page's version has no concur stamp")
        elif e["op"] == "concur":
            if nid not in known:
                raise Refused("AnchorGone", f"the decision {nid} is no longer on the page")
            concurs[nid] = e["ts"]
        else:
            concurs.pop(nid, None)

    def tagged(tag):
        return set_attr(set_attr(tag, "data-format", "1"), "data-rev", rev).encode("latin-1")

    def region(i, value):
        body = island_json(value, plain_letters).encode()
        return (i["at"], i["end"], tagged(i["tag"]) + body) if stamped else (i["start"], i["end"], body)

    splices = [region(isl, notes)]
    if concurs_kept and cis:
        splices.append(region(cis, concurs))
    elif concurs_kept and concurs:
        tag = '<script type="application/json" id="report-concurs">'
        splices.append((isl["close"], isl["close"], (tagged(tag) if stamped else tag.encode()) + island_json(concurs, plain_letters).encode() + b"</script>"))
    mirror = ("<!--\nREADER NOTES —\n" + comment_safe(build_map(label, notes, anchors, concurs)) + "\n-->").encode()
    _, was, body = scan(s)
    if was and was[0] > isl["close"]:
        if was[1] is None:
            raise Refused("UnterminatedMirror", "the page's copy of the notes has no end")
        splices.append((*was, mirror))
    else:
        body = body if body is not None else len(raw)
        splices.append((body, body, mirror))
    out, o = [], 0
    for start, end, data in sorted(splices, key=lambda x: x[0]):
        if start < o:
            raise Refused("Overlap", "the page's note blocks are tangled together")
        out += [raw[o:start], data]
        o = end
    new = b"".join(out) + raw[o:]
    back, stamps = read_notes(new)
    if back != notes or (concurs_kept and stamps != concurs):
        raise Refused("Unreadable", "the notes did not read back as written")
    return new


def with_islands(raw):
    """A page that never took notes, given empty blocks for them."""
    if find_island(raw.decode("latin-1"), "report-notes"):
        return raw
    blocks = (b'<script type="application/json" id="report-notes" data-format="1">{}</script>\n'
              b'<script type="application/json" id="report-concurs" data-format="1">{}</script>\n')
    body = scan(raw.decode("latin-1"))[2]
    body = body if body is not None else len(raw)
    return raw[:body] + blocks + raw[body:]


def diff(before, after):
    """The exact entries added and taken away, so what someone else wrote meanwhile is kept."""
    edits = []
    old, new = before["notes"], after["notes"]
    key = lambda n: (n["text"], n.get("ts"))
    for nid in {**old, **new}:
        a, b = old.get(nid) or [], new.get(nid) or []
        edits += [{"op": "delete", "nid": nid, "text": n["text"], "ts": n.get("ts")} for n in a if key(n) not in {key(m) for m in b}]
        edits += [{"op": "add", "nid": nid, **n} for n in b if key(n) not in {key(m) for m in a}]
    for nid in {**before["concurs"], **after["concurs"]}:
        a, b = before["concurs"].get(nid), after["concurs"].get(nid)
        if a != b:
            edits.append({"op": "concur", "nid": nid, "ts": b} if b else {"op": "unconcur", "nid": nid})
    return edits


def apart():
    """HOTIRON_HOME: a second Hotiron beside the first, with a list and a window of its own (tools/try-hands)."""
    home = Path(os.environ.get("HOTIRON_HOME") or ".")
    return home if home.is_absolute() else None


def state_home():
    if apart():
        return apart()
    home = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return (home if home.is_absolute() else Path.home() / ".local/state") / "hotiron"


def keep_copy(path, raw, most=8):
    """The file as it was, before each write. The first is kept for good, being the page as its agent left it, and the last eight."""
    d = state_home() / "backups" / hashlib.sha256(os.fsencode(path)).hexdigest()[:24]
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(d / f"{time.time_ns()}{path.suffix}", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
    for old in sorted(d.iterdir())[1:-most]:
        old.unlink()


def exchange(a, b):
    """Swap two files in one step. False where the disk can't."""
    try:
        done = ctypes.CDLL(None, use_errno=True).renameat2(-100, os.fsencode(a), -100, os.fsencode(b), 2)
    except AttributeError:
        return False
    if done and ctypes.get_errno() not in (errno.EINVAL, errno.ENOSYS, errno.EOPNOTSUPP):
        raise OSError(ctypes.get_errno(), "the file could not be replaced", str(b))
    return not done


def replace(path, new, old):
    """Swap the file in one step, unless somebody else wrote it since `old` was read."""
    keep_copy(path, old)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{time.time_ns()}")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, path.stat().st_mode & 0o777)
        with os.fdopen(fd, "wb") as f:
            f.write(new)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, path.stat().st_mode & 0o777)
        if path.read_bytes() != old:
            raise Refused("Changed", "the file was rewritten while the note was being saved; trying again")
        if not exchange(tmp, path):
            os.replace(tmp, path)
        elif tmp.read_bytes() != old:
            # Somebody wrote it in the instant between. Theirs goes back, and anything written since is kept.
            exchange(tmp, path)
            if (late := tmp.read_bytes()) != new:
                keep_copy(path, late)
            raise Refused("Changed", "the file was rewritten while the note was being saved; trying again")
    finally:
        tmp.unlink(missing_ok=True)


def now_rev():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def save_loose(path, edits, anchors, label, concurs_kept, plain):
    """Write edits into a kit page or a plain one."""
    if not edits:
        return
    reading.checked_file(path)
    lock = path
    if plain:  # no other program saves notes into such a page, so nothing is left beside it
        lock = state_home() / "locks" / hashlib.sha256(os.fsencode(path)).hexdigest()[:24]
        lock.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with reading.review_lock(lock):
        raw = path.read_bytes()
        base = with_islands(raw) if plain else raw
        new = plan(base, edits, anchors, label, concurs_kept, now_rev(), "" if plain else str(path))
        if new != raw:
            replace(path, new, raw)


# ---- the page's own label ----------------------------------------------------------
# What the reader last did with the page, and when, kept on the notes block's own tag as data-label. Every writer of
# format 1 carries an attribute it does not know (agent-skills, decision-brief/fixtures/notes-format, "The label").

LABEL = "data-label"


def read_label(raw):
    """The page's label, or None when it has none."""
    i = find_island(raw.decode("latin-1"), "report-notes")
    v = attr(i["tag"], LABEL) if i else None
    return None if v is None else unescape(v)


def labelled(raw, text):
    """The file with its label set to `text`, or taken off for None. Only the notes block's opening tag changes."""
    isl = find_island(raw.decode("latin-1"), "report-notes")
    if not isl:
        raise Refused("NoIsland", "the page has no block for notes")
    tag = isl["tag"]
    if text is None:
        tag = re.sub(r"""(?<!\s)\s+%s\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'>]+)""" % LABEL, "", tag, count=1, flags=re.I)
    else:
        tag = set_attr(tag, LABEL, escape(text).encode("ascii", "xmlcharrefreplace").decode())
    new = raw[:isl["at"]] + tag.encode("latin-1") + raw[isl["start"]:]
    if read_notes(new) != read_notes(raw) or read_label(new) != text:
        raise Refused("Unreadable", "the label did not read back as written")
    return new


def label(path, text, plain):
    """Write the page's label into its file, or take it off. A plain page that never took a note is given its blocks."""
    reading.checked_file(path)
    lock = path
    if plain:
        lock = state_home() / "locks" / hashlib.sha256(os.fsencode(path)).hexdigest()[:24]
        lock.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with reading.review_lock(lock):
        raw = path.read_bytes()
        if text is None and read_label(raw) is None:
            return
        new = labelled(with_islands(raw) if plain else raw, text)
        if new != raw:
            replace(path, new, raw)


def save_brief(path, request):
    """What a built brief's own script posts: its reading time and its note edits."""
    if not isinstance(request, dict) or set(request) != {"format", "reading", "note_edits"} or request["format"] != 1:
        raise reading.ReadingError("unsupported checkpoint format")
    reading.checked_file(path)
    with reading.review_lock(path):
        raw = path.read_bytes()
        original = raw.decode("utf-8")
        _, meta = fmt.island(original, "brief-meta")
        revision = fmt.content_revision(original, meta["id"], meta["purpose"])
        given, edits, lost = request["reading"], request["note_edits"], []
        if isinstance(given, dict) and given.get("document") == meta["id"] and given.get("revision") != revision and revision == meta["revision"]:
            # The agent rebuilt the page while it was open. Its reading time was for words that are gone, so it is set
            # aside; the notes are not. Before, both were refused, and every note written after the rebuild stayed in
            # the open window and never reached the file or the agent (21 December: 20 notes on a page).
            acknowledged, changed = reading.validate_session(given, meta["id"]), original
            if not isinstance(edits, list):
                raise reading.ReadingError("invalid note edit list")
            anchors = set(fmt.Page(original).targets)
            lost = [e for e in edits if isinstance(e, dict) and e.get("op") != "delete" and e.get("anchor") not in anchors]
            edits = [e for e in edits if e not in lost]
        else:
            changed, acknowledged = reading.plan_reading_write(original, given, fmt)
        changed = reading.plan_note_edits(changed, edits, fmt)
        if fmt.content_revision(changed, meta["id"], meta["purpose"]) != revision:
            raise reading.ReadingError("the save would have changed the page itself")
        if changed != original:
            replace(path, changed.encode("utf-8"), raw)
    return {"state": "saved", "acknowledged": acknowledged, "file_revision": revision, **({"lost": lost} if lost else {})}


# ---- looking at a page -------------------------------------------------------------

def brief_meta(text):
    """A built brief's identity when its own save will be accepted, else None."""
    try:
        _, meta = fmt.island(text, "brief-meta")
        fmt.island(text, "report-reading")
        fmt.notes(text)
        reading.read_record(text, fmt)
        same = fmt.content_revision(text, meta["id"], meta["purpose"]) == meta["revision"]
        return {"id": meta["id"], "revision": meta["revision"]} if same else None
    except (ValueError, KeyError, TypeError):
        return None


def kind_of(path, raw):
    if path.suffix.lower() in MARKDOWN:
        return "markdown"
    s = raw.decode("latin-1")
    if find_island(s, "report-reading") and find_island(s, "brief-meta"):
        try:
            if brief_meta(raw.decode("utf-8")):
                return "brief"
        except UnicodeDecodeError:
            pass
    return "kit" if find_island(s, "report-notes") and find_notes_js(s) is not None else "plain"


def apart_from_notes(raw):
    """The page's bytes in pieces, without the reader's notes and the comment that repeats them."""
    s, cuts = raw.decode("latin-1"), []
    for name in ("report-notes", "report-concurs", "report-reading"):
        i = find_island(s, name)
        if i:
            cuts.append((i["at"], i["close"]))
    mirror = scan(s)[1]
    if mirror and mirror[1]:
        cuts.append(mirror)
    o = 0
    for a, b in sorted(cuts) + [(len(raw), 0)]:
        if a >= o:
            yield raw[o:a]
            o = b


def authored(raw):
    """A fingerprint of everything but the reader's notes, so a saved note is not news."""
    h = hashlib.sha256()
    for piece in apart_from_notes(raw):
        h.update(b"".join(piece.split()))  # a block put in or taken out moves the spaces around it
    return h.hexdigest()


def without(text):
    """The page without its scripts, styles, drawings and comments. One that never ends is left in, and is looked for once."""
    out, at, endless = [], 0, set()
    look = 0
    while m := UNREAD.search(text, look):
        kind = (m[1] or "--").lower()
        end = None if kind in endless else (UNREAD_END[kind].search(text, m.end()))
        if not end:
            endless.add(kind)
            look = m.end()
            continue
        out += [text[at:m.start()], " "]
        at = look = end.end()
    return "".join(out) + text[at:]


UNREAD = re.compile(r"<(script|style|svg)\b|<!--", re.I)
UNREAD_END = {"--": re.compile("-->"), **{k: re.compile(rf"</{k}\s*>", re.I) for k in ("script", "style", "svg")}}
TAG = re.compile(r"<[^<>]+>")


def between(text, name):
    """What the first <name> holds, or None."""
    start = re.compile(rf"<{name}\b[^<>]*>", re.I).search(text)
    end = start and re.compile(f"</{name}>", re.I).search(text, start.end())
    return text[start.end():end.start()] if end else None


def title_and_words(path, raw):
    text = raw.decode("utf-8", "replace")
    if path.suffix.lower() in MARKDOWN:
        m = re.search(r"^#\s+(.+?)\s*#*$", text, re.M)
        return (re.sub(r"[*_`]", "", m[1]) if m else path.stem), " ".join(text.split())[:200000]
    title = between(text, "title")
    title = between(text, "h1") if title is None else title
    title = " ".join(unescape(TAG.sub(" ", title or "")).split())
    words = " ".join(unescape(TAG.sub(" ", without(text))).split())
    return (title or path.stem)[:300], words[:200000]
