"""Hand gestures: the recogniser's files, and the one address that may use the camera.

The recogniser is Google's MediaPipe Tasks Vision with its gesture model, both Apache-2.0. They are fetched once, when the
person asks, and checked against the hashes below (the same files, and the same care, as Squid Ivy). It is served at

  h.<secret>.localhost   the camera view, while hands are on

which no page is told. Its own rules let it load from that address and nowhere else, so it can't send a picture out: the
recogniser does try to report its use to Google, and is stopped here."""
import hashlib, os, re, secrets, shutil, tarfile, urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
FILES = {"vision_bundle.mjs": "17897aaa970254b67480e15e574a07eefff881b837e64e686e0b09ccd1db80e6",
         "wasm/vision_wasm_internal.js": "6923fb81cd329cc178bf6431810b075a5318ed82d4727ed0c14b99b4657159bb",
         "wasm/vision_wasm_internal.wasm": "f576c8eb51efd419e700b13c5802cfb9df1d150e1ada442a73eb1194bb2683e3",
         "gesture_recognizer.task": "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482"}
PACKAGE = ("https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-1.4.0.tgz", 9059348, "90c7f13f997d961821da79409f9bfa4c943641e5786d2142da26970a74adfae1")
MODEL = ("https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task", 8373440, FILES["gesture_recognizer.task"])
TOTAL = PACKAGE[1] + MODEL[1]
OURS = {"/": ("index.html", "text/html"), "/eye.js": ("eye.js", "text/javascript"), "/signs.js": ("signs.js", "text/javascript")}
KINDS = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm", ".task": "application/octet-stream"}
MAY = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; connect-src 'self'; "
       "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def cache():
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")


def folder():
    return cache() / "hotiron/hands"


def right(where):
    """Every file there, each the one it should be."""
    try:
        return all(hashlib.sha256((where / f).read_bytes()).hexdigest() == want for f, want in FILES.items())
    except OSError:
        return False


def ready():
    return (folder() / "complete").is_file()


def near():
    """The same files, when Squid Ivy has fetched them already."""
    return cache() / "squid-ivy/hands" if right(cache() / "squid-ivy/hands") else None


def fetch(on_progress=lambda done: None):
    """Both downloads, checked, then put in place together. A wrong byte anywhere leaves nothing behind."""
    if ready():
        return
    new = folder().with_name("hands.new")
    shutil.rmtree(new, ignore_errors=True)
    (new / "wasm").mkdir(parents=True, mode=0o700)
    try:
        if theirs := near():
            for f in FILES:
                shutil.copyfile(theirs / f, new / f)
        else:
            before = 0
            for (url, size, want), name in ((PACKAGE, "package.tgz"), (MODEL, "gesture_recognizer.task")):
                digest, got = hashlib.sha256(), 0
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=30) as r, (new / name).open("wb") as f:
                    while got <= size and (chunk := r.read(1 << 16)):
                        got += len(chunk)
                        digest.update(chunk)
                        f.write(chunk)
                        on_progress(before + got)
                if got != size or digest.hexdigest() != want:
                    raise ValueError("The hand recogniser did not arrive as expected, so it was thrown away. Try again later")
                before += got
            with tarfile.open(new / "package.tgz") as tar:
                for name in FILES:
                    if name != "gesture_recognizer.task":
                        (new / name).write_bytes(tar.extractfile("package/" + name).read())
            (new / "package.tgz").unlink()
        if not right(new):
            raise ValueError("The hand recogniser is not the one it should be, so it was thrown away")
        (new / "complete").touch()
        shutil.rmtree(folder(), ignore_errors=True)
        new.rename(folder())
    finally:
        shutil.rmtree(new, ignore_errors=True)


class Eye:
    """The camera view's address. There is none while hands are off."""
    def __init__(self, port):
        self.port, self.host, self.nonce = port, None, None

    def on(self):
        self.host, self.nonce = f"h.{secrets.token_hex(16)}.localhost:{self.port}", secrets.token_urlsafe(16)
        return {"url": f"http://{self.host}/", "nonce": self.nonce}

    def off(self):
        self.host = self.nonce = None

    def asked(self, h):
        host = h.headers.get_all("Host") or []
        return len(host) == 1 and re.fullmatch(r"h\.[0-9a-f]{32}\.localhost:\d+", host[0]) is not None

    def answer(self, h, sites):
        path, want, site = urlsplit(h.path).path, h.headers.get("Sec-Fetch-Dest"), h.headers.get("Sec-Fetch-Site")
        if h.headers["Host"] != self.host or (site != "none" if want == "document" else site != "same-origin") or (want == "document") != (path == "/"):
            return sites.refuse(h)
        if path in OURS:
            file, kind = ROOT / "web/hands" / OURS[path][0], OURS[path][1]
        elif path[1:] in FILES:
            file, kind = folder() / path[1:], KINDS[Path(path).suffix]
        else:
            return sites.refuse(h)
        sites.body(h, file.read_bytes(), kind, {"Content-Security-Policy": MAY, "Cross-Origin-Resource-Policy": "same-origin", "Permissions-Policy": "microphone=(), geolocation=(), display-capture=()"})
