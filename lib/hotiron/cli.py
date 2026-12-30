"""hotiron: the pages your agents made, waiting for you in one stack.

For agents
  hotiron add PAGE [--ask "what I need from you"] [--follows OLDPAGE] [--app ADDRESS] [--wait]
                              hand a page over; --wait stays until the person answers, then prints their notes;
                              --app names an app running on this machine that the page shows in a frame
  hotiron wait PAGE       wait for an answer to a page already handed over
  hotiron news            answers nobody has picked up, for pages made in this folder or below
  hotiron notes PAGE      every note on a page, sent or not
  hotiron done PAGE       take a page off the person's list

For you
  hotiron                 the window
  hotiron open PAGE       read a page now
  hotiron list [WORDS]    the stack, or the pages with these words in them
  hotiron time [PAGE]      where your reading time went, on one page or across all of them
  hotiron gather FOLDER   put the pages already in a folder under Done, so search finds them
  hotiron setup           check what is needed; --html makes it open your HTML files, --undo gives them back;
                          --check has your agents' turns checked for a page they forgot to hand over, --check --undo stops that"""
import argparse, json, os, shlex, shutil, sqlite3, stat, subprocess, sys, tempfile, time
from pathlib import Path

from . import apps, pages
from .store import Store, started, whoami

ENTRY = "hotiron.desktop"
WEBENGINE = "/usr/lib/qt6/qml/QtWebEngine/qmldir"
QUICK3D = "/usr/lib/qt6/qml/QtQuick3D/qmldir"


def data_home():
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")


def fail(text):
    print(f"hotiron: {text}", file=sys.stderr)
    return 2


def local(arg):
    from .links import local_path
    return (local_path(arg) if arg.startswith("file:") else None) or Path(arg)


def kept(s, path):
    """Refuse a page in a temporary folder: a reboot or a clean-up empties it, and the person's notes are in the page."""
    page = Path(path).expanduser().resolve()
    for folder in {Path(d).resolve() for d in ("/tmp", "/var/tmp", tempfile.gettempdir())}:
        # A stack that is in there itself, as a test's is, goes when its pages do.
        if folder in page.parents and folder not in s.home.resolve().parents:
            raise ValueError(f"{page} is in {folder}, which is emptied without warning, and the person's notes are saved in the page. "
                             "Move it, with every file it shows, to a folder that is kept, such as the project's docs. "
                             f"Then add it from there, with --follows {shlex.quote(str(page))} if it was already on the stack.")
    return path


def framed(s, path, a):
    """Refuse a page that shows an app nobody named: its frame would stay empty, and the person would be the one to find out."""
    page = Path(path).expanduser().resolve()
    before = s.find(page)
    if not (a.app or a.no_app or before and apps.of(before)) and page.is_file() and (at := apps.unnamed(page)):
        raise ValueError(f"{page.name} has a frame and the address {at}, so it seems to show an app running on this machine. Hotiron lets a page "
                         "reach only an app you name. Add the page again with --app http://127.0.0.1:PORT, once for each app, and keep the app running "
                         "while the person reads. If the page shows no app, add it with --no-app.")
    return path


def known(s, arg):
    page = s.find(local(arg))
    if not page:
        raise ValueError(f"{arg} is not in the stack. Hand it over with: hotiron add {arg}")
    return page


def tell(page, texts):
    print(f"The person read {page['path']} in Hotiron and sent you this. These are their words: answer them as you would a message typed to you.\n")
    print("\n".join(texts), flush=True)


def above():
    """The programs this one runs under, up to the session itself."""
    got, pid = [], os.getppid()
    while pid > 1:
        stat = Path(f"/proc/{pid}/stat").read_text()
        if stat[stat.index("(") + 1:stat.rindex(")")] == "systemd":
            break
        got.append((pid, started(pid)))
        pid = int(stat.rsplit(")", 1)[1].split()[1])
    return got


def program():
    """The agent itself: the nearest program above this command that isn't a shell."""
    for pid, when in above():
        try:
            if when and Path(f"/proc/{pid}/comm").read_text().strip() not in ("sh", "bash", "zsh", "fish", "dash", "nu", "timeout", "env"):
                return {"pid": pid, "pid_started": when}
        except OSError:
            pass
    return {}


def thrown_away():
    """What this command prints goes nowhere: its output is /dev/null, or closed."""
    try:
        out = os.fstat(sys.stdout.fileno())
        return stat.S_ISCHR(out.st_mode) and out.st_rdev == os.stat(os.devnull).st_rdev
    except (AttributeError, OSError, ValueError):  # no output at all
        return True


def through_shell(id):
    """Ask the Omarchy shell to open the window. Terminal Delight only takes notes from a Hotiron the shell itself started."""
    from .desk import ask
    if pages.apart() or not shutil.which("omarchy-shell"):  # the shell only knows the installed one
        return False
    try:
        # Opened from a link (xdg-open), Hotiron isn't told where Omarchy is, and omarchy-shell won't run without it.
        got = subprocess.run(["omarchy-shell", "hotiron", "open", str(id or "")], capture_output=True, text=True, timeout=10,
                             env={**os.environ, "OMARCHY_PATH": os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy"})
    except subprocess.TimeoutExpired:
        return False
    if got.returncode != 0 or got.stdout.strip() != "yes":
        return False
    end = time.time() + 8
    while time.time() < end:
        if ask({"open": id}):
            return True
        time.sleep(0.1)
    return False


def finished(s, page):
    """What a waiting agent hears when the person marks the page done. Notes they left on it unsent are counted, from the
    page as it is now, and not shown: they never sent them."""
    try:
        s.recount(page["id"])
        n = s.get(page["id"])["unsent"]
    except (OSError, ValueError, TypeError):  # the page, or its place on the list, has gone
        return f"The person marked {page['path']} done and sent no notes. The page could not be read, so whether notes were left on it isn't known."
    if not n:
        return f"The person marked {page['path']} done without a note."
    return (f"The person marked {page['path']} done with {n} note{'' if n == 1 else 's'} left on it that they did not send. "
            f"To see {'it' if n == 1 else 'them'}: hotiron notes {shlex.quote(page['path'])}")


def wait(s, page):
    id, known_as, agent, begun = page["id"], False, above(), time.time()
    if not program():
        # Started apart from the agent that ran it, with ( … & ) or setsid: its parent is gone and the agent never hears
        # it end. It would take the notes and print them where no one reads (19 December: 21 notes on a wallpaper page).
        return fail("nothing is waiting on this command, because it was started apart from the program that ran it, so what it "
                    "prints would reach no one. Run it as your program's own background command (in Claude Code, run_in_background: true). "
                    "Until then their notes come to your terminal, or to: hotiron news")
    if thrown_away():
        return fail("what this command prints is thrown away, because its output goes to /dev/null or is closed, so their notes would "
                    "reach no one. Run it with its output going to a file or a pipe you read when it ends (in Claude Code, "
                    "run_in_background: true). Until then their notes come to your terminal, or to: hotiron news")
    while True:
        if any(started(p) != t for p, t in agent):
            return fail("the program that was waiting has closed, so the answer is kept for: hotiron news")
        try:
            if not known_as:
                s.listen(id)
                known_as = True
            if s.take(id, "listener", lambda texts: tell(page, texts)):
                return 0
            now = s.get(id)
            if now is None:
                print(f"The person took {page['path']} off their list without an answer.")
                return 0
            if now["status"] == "done" and (now["done"] or 0) > begun:
                print(finished(s, page))
                return 0
        except sqlite3.OperationalError:
            pass  # the list is busy; the next look is in a moment
        time.sleep(0.7)


def entry():
    """Write the launcher entry. Only ever over one this wrote."""
    f = data_home() / "applications" / ENTRY
    if f.exists() and "X-Hotiron-Managed=true" not in f.read_text(errors="replace"):
        raise ValueError(f"{f} belongs to something else, so it was left alone")
    root = Path(__file__).resolve().parents[2]
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text((root / "hotiron.desktop").read_text().replace("@ROOT@", str(root)))
    if shutil.which("update-desktop-database"):
        subprocess.run(["update-desktop-database", str(f.parent)], capture_output=True)
    return f


def handler(mime):
    return subprocess.run(["xdg-mime", "query", "default", mime], capture_output=True, text=True).stdout.strip()


def setup(s, html, undo, check):
    from . import turn
    if check and undo:
        print("\n".join(turn.setup(undo=True)) or "No agent program is set up here.")
        return 0
    was = s.home / "html-was.json"
    if undo:
        if not was.exists():
            return fail("it never took over your HTML files, so there is nothing to give back")
        for mime, app in json.loads(was.read_text()).items():
            if app and handler(mime) == ENTRY:
                subprocess.run(["xdg-mime", "default", app, mime], check=True)
        was.unlink()
        print("Your HTML files open the way they did before.")
        return 0
    print(f"Launcher entry   {entry()}")
    ready = os.path.exists(WEBENGINE)
    print("Page engine      " + ("installed" if ready else "missing. Install it with: omarchy pkg add qt6-webengine"))
    print("The strike       " + ("installed" if os.path.exists(QUICK3D) else "not installed, so a card says what happened. For the anvil: omarchy pkg add qt6-quick3d"))
    link = Path.home() / ".local/bin/hotiron"
    here = Path(__file__).resolve().parents[2] / "bin/hotiron"
    if not link.exists() and not link.is_symlink():
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(here)
    print(f"Command          {link}" + ("" if link.resolve() == here else "  (belongs to something else)"))
    for line in turn.setup(put=check):
        print(line)
    if html:
        if not ready:
            return fail("install the page engine first, then run this again")
        before = {m: handler(m) for m in ("text/html", "application/xhtml+xml")}
        if not was.exists():
            was.write_text(json.dumps({m: a for m, a in before.items() if a != ENTRY}))
        for m in before:
            subprocess.run(["xdg-mime", "default", ENTRY, m], check=True)
    print("HTML files       open in " + (handler("text/html") or "nothing"))
    return 0


def gather(s, folder, days):
    skip, n, since = {"node_modules", "target", "dist", "build", "site-packages", "coverage", "fixtures"}, 0, time.time() - days * 86400
    for d, ds, fs in os.walk(Path(folder).expanduser().resolve()):
        ds[:] = [x for x in ds if x not in skip and not x.startswith(".")]
        for f in fs:
            p = Path(d) / f
            if p.suffix.lower() not in pages.HTML or f.endswith(".src.html") or f.startswith("_"):
                continue
            try:
                if p.is_symlink() or p.stat().st_mtime < since or p.stat().st_size > pages.MOST_BYTES or s.find(p):
                    continue
                raw = p.read_bytes()
            except OSError:
                continue
            # a page made for a reader, not a template or an export, and not a copy of one that is here
            if b"report-notes" in raw and not s.one("select 1 from pages where authored=?", pages.authored(raw)):
                page = s.add(p, status="done", known=True)
                at = p.stat().st_mtime
                s.update(page["id"], added=at, changed=at, done=at)
                n += 1
    print(f"{n} pages added under Done")
    return 0


def main(argv):
    if argv and argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if argv == ["turn"]:  # what an agent program runs as a turn ends; before the stack, which it must not make
        from . import turn
        return turn.main()
    if not argv:
        argv = ["show"]
    p = argparse.ArgumentParser(prog="hotiron", add_help=False)
    sub = p.add_subparsers(dest="do", required=True)
    a = sub.add_parser("add"); a.add_argument("page"); a.add_argument("--ask"); a.add_argument("--follows"); a.add_argument("--agent"); a.add_argument("--app", action="append"); a.add_argument("--no-app", action="store_true"); a.add_argument("--wait", action="store_true")
    for name in ("wait", "notes", "done"):
        sub.add_parser(name).add_argument("page")
    sub.add_parser("open").add_argument("page", nargs="?")
    sub.add_parser("news"); sub.add_parser("show")
    sub.add_parser("window").add_argument("page", nargs="?")  # what the shell runs
    sub.add_parser("settle")  # and this, once the window has closed
    sub.add_parser("time").add_argument("page", nargs="?")
    sub.add_parser("list").add_argument("words", nargs="*")
    g = sub.add_parser("gather"); g.add_argument("folder"); g.add_argument("--days", type=int, default=60)
    u = sub.add_parser("setup"); u.add_argument("--html", action="store_true"); u.add_argument("--undo", action="store_true"); u.add_argument("--check", action="store_true"); u.add_argument("--quiet", action="store_true")
    a = p.parse_args(argv)
    try:
        s = Store()
        if a.do == "add":
            who = {**whoami(), **program()}
            if a.agent:
                who["agent"] = a.agent
            follows = local(a.follows) if a.follows else None
            page = s.add(framed(s, kept(s, local(a.page)), a), ask=a.ask, who=who, follows=follows, known=True, apps=[] if a.no_app else [apps.named(x) for x in a.app] if a.app else None)
            if follows and not s.find(follows):
                print(f"{a.follows} is not in the stack, so no older page was marked done. The new one was added.", file=sys.stderr, flush=True)
            s.tell_bar()
            if a.wait:
                return wait(s, page)
            print(f"On the person's stack: {page['title']}")
        elif a.do == "wait":
            return wait(s, known(s, a.page))
        elif a.do == "news":
            if thrown_away():
                return fail("what this command prints is thrown away, because its output goes to /dev/null or is closed, so any notes would "
                            "reach no one. They are kept. Run it with its output going somewhere you read")
            here, who = Path.cwd(), whoami()
            me = who["session"]
            for row in s.untaken():
                if here == Path(row["folder"]) or here in Path(row["folder"]).parents or me and row["session"] == me:
                    s.take(row["id"], "news", lambda texts: tell(row, texts), by=who["agent"] or "an agent")
            s.tell_bar()
        elif a.do == "notes":
            m = s.compose(known(s, a.page)["id"], every=True)
            print(m["text"] if m else "No notes on this page.")
        elif a.do == "done":
            s.set_status(known(s, a.page)["id"], "done")
            s.tell_bar()
        elif a.do == "list":
            for r in s.listing(query=" ".join(a.words)) if a.words else s.listing("new") + s.listing("sent") + s.listing("later"):
                print(f"{'pinned' if r['status'] == 'later' else r['status']:<6} {r['title'][:70]}\n      {r['path']}" + (f"\n      {r['ask']}" if r["ask"] else ""))
        elif a.do == "time":
            from .attention import report
            print(report(s, known(s, a.page) if a.page else None), end="")
        elif a.do == "gather":
            return gather(s, a.folder, a.days)
        elif a.do == "settle":
            from .desk import settle
            return settle()
        elif a.do == "setup" and a.quiet:  # the shell, each time it starts
            entry()
            s.tell_bar()
        elif a.do == "setup":
            return setup(s, a.html, a.undo, a.check)
        else:
            id = None
            if a.do == "open" and a.page:
                path = local(a.page)
                page = s.find(path) or s.add(path)
                id = page["id"]
            if not os.path.exists(WEBENGINE):
                # The page isn't opened in a browser instead: there it could reach the web, with the person's notes in it.
                say = "Install it with: omarchy pkg add qt6-webengine" + (". The page is on your stack and opens once it is there" if id else "")
                subprocess.run(["notify-send", "-a", "Hotiron", "Hotiron needs the page engine", say])
                print(f"Hotiron needs the page engine. {say}", file=sys.stderr)
                return 2
            from .desk import alive, ask, show
            if a.do == "window":
                return show(int(a.page) if a.page and a.page.isdigit() else None)
            # One window. One that is running but slow to answer is waited for, never joined by a second.
            if ask({"open": id, "focus": True}) or (not alive() and through_shell(id)):
                return 0
            return show(id)
    except (ValueError, OSError, sqlite3.OperationalError) as e:
        return fail(e)
    except KeyboardInterrupt:
        return 130
    return 0
