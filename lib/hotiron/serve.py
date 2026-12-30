"""What an open page may load from the disk, and how it is handed over.

A browser that opens a file shows what is beside it (pictures, sound, styles,
frames) and never lets the page read any of it. The engine in the window can't do
that: it loads nothing beside a file, or lets the page read every file you own. So
each page is served here, at an address of its own whose path is the file's path:
relative links, ../ and /absolute ones all land where they do on the disk.

  p.<page>.localhost     the page, and what it shows from its own folder
  q.<page>.localhost     what it shows from anywhere else: shown, and unreadable to it
  f<n>.<page>.localhost  one frame each, so no frame can read another

The kind of every request is the browser's own word for it (Sec-Fetch-*), which a
page can't forge. Anything a script asks for itself is refused, except the
sounds, pictures and models in the page's own folder."""
import html, json, mimetypes, re, secrets
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from . import pages

ROOT = Path(__file__).resolve().parents[2]
MORE = {".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf", ".mjs": "text/javascript", ".js": "text/javascript", ".opus": "audio/ogg",
        ".flac": "audio/flac", ".m4a": "audio/mp4", ".mkv": "video/x-matroska", ".mov": "video/mp4", ".webp": "image/webp", ".avif": "image/avif", ".wasm": "application/wasm",
        ".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".vtt": "text/vtt", ".md": "text/plain", ".markdown": "text/plain"}
MEDIA = re.compile(r"(image|audio|video|model)/|application/(ogg|wasm)$")
WANTS = {"image": re.compile("image/"), "audio": MEDIA, "video": MEDIA, "track": re.compile("text/vtt"), "style": re.compile("text/css"), "font": re.compile("font/|application/(x-)?font"),
         "script": re.compile("text/javascript"), "worker": re.compile("text/javascript"), "empty": MEDIA,
         "iframe": re.compile("text/(html|plain)|application/(pdf|xhtml)|image/"), "frame": re.compile("text/html"), "object": re.compile("image/|application/pdf"), "embed": re.compile("image/|application/pdf")}
FILE_URL = re.compile(rb"""((?:\s(?:src|poster|srcset|data)\s*=\s*["']?|url\(\s*["']?|<link\b[^<>]*?\shref\s*=\s*["']?))file://(?:localhost)?/""", re.I)
CHUNK = 1 << 18
RUNS = ("text/html", "application/xhtml+xml", "image/svg+xml", "text/javascript")  # what can run a script; a PDF given the walls is blocked whole
PAGE_HOST = re.compile(r"(?:[pq]|f[0-9a-f]{16})\.([0-9a-f]{32})\.localhost:(\d+)")


def walls(token, port, apps=()):
    """What a page may reach: its own addresses, and nothing past them. The page holds the reader's notes, and a request
    that left could carry them before the reader chose to send them anywhere. The web opens only at a person's press, in
    their own browser (Reader.qml). Sent with everything that can run a script, so its frames and workers are held by the same walls.
    A frame made of data: or blob: takes the walls of the page that made it, and a PDF's frame is one.
    `apps`: the apps on this machine its agent named for it (apps.py), shown in a frame and reached no other way."""
    own = f"'self' http://*.{token}.localhost:{port}"
    return (f"default-src {own} data: blob:; script-src {own} 'unsafe-inline' 'unsafe-eval' 'wasm-unsafe-eval' data: blob:; "
            f"style-src {own} 'unsafe-inline' data: blob:; worker-src {own} blob:" + (f"; frame-src {own} data: blob: {' '.join(apps)}" if apps else ""))


def kind(path):
    return MORE.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def script(value):
    """JSON that is safe inside a script element."""
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def markdown(page, raw, notes, colours):
    t = (ROOT / "web/markdown.html").read_text()
    for mark, value in {"@@TITLE@@": html.escape(page["title"]), "@@LIB@@": (ROOT / "web/markdown-it.min.js").read_text().replace("</script", "<\\/script"),
                        "@@THEME@@": script(colours), "@@NOTES@@": script(notes), "@@SOURCE@@": script(raw.decode("utf-8", "replace"))}.items():
        t = t.replace(mark, value)
    return t.encode()


class Sites:
    """The addresses of the open pages."""
    def __init__(self, port):
        self.port, self.pages, self.frames, self.apps = port, {}, {}, {}

    def open(self, token, id, path, apps=()):
        self.pages[token], self.apps[token] = (id, path), tuple(apps)
        return self.url("p", token, path)

    def let_in(self):
        """Every app named for a page opened here. One at Hotiron's own port is none."""
        return {a for named in list(self.apps.values()) for a in named if not a.endswith(f":{self.port}")}

    def url(self, label, token, path):
        return f"http://{label}.{token}.localhost:{self.port}{quote(str(path))}"

    def file(self, url):
        """The file a page's own link means, or None for an address that isn't one of these."""
        u = urlsplit(url)
        part = (u.hostname or "").split(".")
        if u.scheme == "http" and u.port == self.port and len(part) == 3 and part[2] == "localhost" and part[1] in self.pages:
            return Path(unquote(u.path))
        return None

    def answer(self, h, desk):
        """Serve one GET to a page's address."""
        host = h.headers.get_all("Host") or []
        m = re.fullmatch(r"([pq]|f[0-9a-f]{16})\.([0-9a-f]{32})\.localhost:%d" % self.port, host[0]) if len(host) == 1 else None
        want, site = h.headers.get("Sec-Fetch-Dest"), h.headers.get("Sec-Fetch-Site")
        if not m or m[2] not in self.pages:
            return self.refuse(h)
        label, token = m[1], m[2]
        id, page = self.pages[token]
        asked = unquote(urlsplit(h.path).path)
        if asked == "/.hotiron/plex.woff2" and label == "p":
            return self.send(h, ROOT / "window/fonts/IBMPlexSans-var.woff2", "font/woff2")
        if "\0" in asked:
            return self.refuse(h)
        path = Path(asked)
        if want == "document":
            # Only the window opens a page, and only the one page lives at this address.
            if label != "p" or site not in ("none", "same-origin") or path != page:
                return self.refuse(h)
            body, extra = desk.draw(id)
            return self.body(h, FILE_URL.sub(rb"\1/", body), "text/html", extra)
        if want not in WANTS or site not in ("same-origin", "same-site"):
            return self.refuse(h)
        path = path.resolve()
        if not WANTS[want].match(kind(path)):
            return self.refuse(h)
        query = "?" + urlsplit(h.path).query if urlsplit(h.path).query else ""
        if want in ("iframe", "frame", "object", "embed"):
            if self.frames.get((token, label)) != path:
                fresh = "f" + secrets.token_hex(8)
                self.frames[token, fresh] = path
                return self.move(h, self.url(fresh, token, path) + query)
        elif not path.is_relative_to(page.parent):
            if want in ("empty", "worker"):
                return self.refuse(h)
            if label != "q":
                return self.move(h, self.url("q", token, path) + query)
        if not path.is_file():
            return self.refuse(h)
        if kind(path) in ("text/html", "text/css") and path.stat().st_size < pages.MOST_BYTES:
            return self.body(h, FILE_URL.sub(rb"\1/", path.read_bytes()), kind(path))
        self.send(h, path, kind(path))

    # ---- replies ----
    def head(self, h, status, kind, size, **more):
        h.send_response(status)
        if kind:
            h.send_header("Content-Type", kind + ("; charset=utf-8" if kind.startswith("text/") and kind != "text/html" else ""))
        h.send_header("Content-Length", str(size))
        h.send_header("Cache-Control", "no-cache")
        h.send_header("Referrer-Policy", "no-referrer")
        h.send_header("X-Content-Type-Options", "nosniff")
        page = PAGE_HOST.fullmatch(h.headers.get("Host") or "")
        if page and kind in RUNS:
            h.send_header("Content-Security-Policy", walls(*page.groups(), self.apps.get(page[1], ())))
        if kind and (kind.startswith("font/") or h.headers.get("Sec-Fetch-Dest") in ("script", "font")):
            h.send_header("Access-Control-Allow-Origin", "*")  # a font or a module from another folder needs it; neither shows its bytes (JSON would, and is refused)
        for k, v in more.items():
            h.send_header(k.replace("_", "-"), v)
        h.end_headers()

    def refuse(self, h):
        self.head(h, 404, None, 0)

    def move(self, h, url):
        self.head(h, 307, None, 0, Location=url)

    def body(self, h, data, kind, extra=None):
        self.head(h, 200, kind, len(data), **(extra or {}))
        h.wfile.write(data)

    def send(self, h, path, kind):
        with path.open("rb") as f:
            size = f.seek(0, 2)
            start, end, part = 0, size - 1, re.fullmatch(r"bytes=(\d*)-(\d*)", h.headers.get("Range", "").strip())
            if part and (part[1] or part[2]):
                if part[1]:
                    start, end = int(part[1]), min(int(part[2]) if part[2] else size - 1, size - 1)
                else:
                    start = max(0, size - int(part[2]))
                if start > end:
                    return self.head(h, 416, None, 0, Content_Range=f"bytes */{size}")
                self.head(h, 206, kind, end - start + 1, Content_Range=f"bytes {start}-{end}/{size}", Accept_Ranges="bytes")
            else:
                self.head(h, 200, kind, size, Accept_Ranges="bytes")
            f.seek(start)
            left = end - start + 1
            while left > 0 and (data := f.read(min(CHUNK, left))):
                h.wfile.write(data)
                left -= len(data)
