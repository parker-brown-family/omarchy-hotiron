"""Where a link on a page goes, and how anything outside this window is opened.

A page is written by an agent or comes off the web, so a link on it may only open
a document. Programs, scripts and launchers are refused, whatever they are named."""
import mimetypes, os, re, shutil, subprocess
from html import unescape
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit, urlunsplit

from . import pages

DOCUMENTS = {".pdf", ".txt", ".log", ".csv", ".tsv", ".json", ".jsonl", ".toml", ".yaml", ".yml", ".xml", ".css", ".diff", ".patch",
             ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".mp4", ".webm", ".mkv", ".mov", ".mp3", ".wav", ".flac", ".ogg", ".opus", ".m4a",
             ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".epub"}
# What a link carries when it is pulled out of a page: papers a person sends to somebody. Never a settings or a data file.
PAPERS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".epub"}
SOURCE = {".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".rs", ".go", ".c", ".h", ".cpp", ".hpp", ".lua", ".qml", ".sh", ".bash", ".sql", ".rb", ".java", ".kt", ".swift"}


def local_path(url):
    u = urlsplit(url)
    return Path(unquote(u.path)) if u.scheme == "file" and u.netloc in ("", "localhost") else None


def detach(argv):
    if shutil.which("uwsm-app") and os.environ.get("WAYLAND_DISPLAY"):
        argv = ["uwsm-app", "--", *argv]
    subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def browser(url):
    """The person's web browser, never whatever opens HTML files: that may be this window."""
    entry = subprocess.run(["xdg-mime", "query", "default", "x-scheme-handler/https"], capture_output=True, text=True).stdout.strip()
    if entry and entry != "hotiron.desktop" and shutil.which("gtk-launch"):
        detach(["gtk-launch", entry.removesuffix(".desktop"), url])
    elif urlsplit(url).scheme in ("http", "https"):
        detach(["xdg-open", url])
    else:
        raise ValueError("no web browser is set")


def leaves(url):
    """Out of this window's walls, to the web or the mail. A page can write what it likes into such an address, a
    person's unsent notes among it, so nobody's goes out before they have seen it whole."""
    return urlsplit(url).scheme.lower() in ("http", "https", "mailto")


def shown(url):
    """An address as the card shows it and as it is then opened: one spelling, all of it plain letters, so what looks
    like one site can't be another."""
    u = urlsplit(url)
    scheme, safe = u.scheme.lower(), "%/:=&?~#+!$,;'@()*[]"
    if scheme == "mailto":
        return {"url": "mailto:" + quote(url.split(":", 1)[1], safe=safe), "to": unquote(u.path), "mail": True}
    try:
        host = (u.hostname or "").encode("ascii" if (u.hostname or "").isascii() else "idna").decode()
        port = f":{u.port}" if u.port else ""
    except (UnicodeError, ValueError):
        host = ""
    if not host:
        raise ValueError("That link has no address a browser could open")
    who = quote(u.netloc.rpartition("@")[0], safe="%:") + "@" if "@" in u.netloc else ""
    at = f"[{host}]" if ":" in host else host
    return {"url": urlunsplit((scheme, who + at + port, quote(u.path, safe=safe), quote(u.query, safe=safe), quote(u.fragment, safe=safe))), "to": host, "mail": False}


def elsewhere(url):
    """An open PDF, in the program the person keeps for PDFs."""
    path = local_path(url)
    if path is None or path.suffix.lower() != ".pdf" or not path.is_file():
        raise ValueError("That PDF is not there any more")
    detach(["xdg-open", str(path)])


ADDRESS = re.compile(r"""(?:https?://|mailto:)[^\s"'<>`]+""", re.I)


def alike(url):
    """An address for comparing, however its letters are escaped and whether or not it ends at the bare host."""
    try:
        u = urlsplit(shown(url)["url"])
    except ValueError:
        return None
    return unquote(urlunsplit(u._replace(path=u.path or "/") if u.netloc else u))


def written(raw, url, pressed):
    """The address the person pressed, as the page's own file spells it, or None. A script can't have put their notes into
    one that was in the file already, outside the notes. The file's spelling is what opens: a script choosing how the
    letters are escaped could say something with that too."""
    want = alike(url)
    if want is None or alike(pressed) != want:
        return None
    for piece in pages.apart_from_notes(raw):
        for m in ADDRESS.finditer(piece.decode("utf-8", "replace")):
            for one in dict.fromkeys((unescape(m[0]), unescape(m[0]).rstrip(").,;:!?*_]\\"))):  # in Markdown and in prose, what follows it is not part of it
                if alike(one) == want:
                    return shown(one)["url"]


def follow(url):
    """('page', path) or ('paper', path) to read here, ('sent', where) once handed to the desktop. Raises with the reason it was not."""
    scheme = urlsplit(url).scheme.lower()
    if scheme in ("http", "https", "mailto"):
        browser(url) if scheme != "mailto" else detach(["xdg-open", url])
        return "sent", "your browser" if scheme != "mailto" else "your mail"
    path = local_path(url)
    if path is None:
        raise ValueError(f"{scheme or 'that'}: links are not opened from a page")
    if path.is_dir():
        detach(["xdg-open", str(path)])
        return "sent", "your files"
    if not path.is_file():
        raise ValueError(f"{path} is not there")
    kind = path.suffix.lower()
    if kind in pages.HTML | pages.MARKDOWN:
        return "page", path
    if kind == ".pdf":
        return "paper", path
    if kind in DOCUMENTS:
        detach(["xdg-open", str(path)])
        return "sent", mimetypes.guess_type(path.name)[0] or "its own program"
    if kind in SOURCE and shutil.which("omarchy-launch-editor"):
        detach(["omarchy-launch-editor", str(path)])
        return "sent", "your editor"
    raise ValueError(f"{path.name} is not a document, so a page can't open it")
