"""An app running on this machine, shown inside a page.

A page reaches nothing past its own addresses (serve.walls), so one that shows a live app would show an empty box.
The agent that hands the page over names the app, `hotiron add PAGE --app http://127.0.0.1:9174`; nothing in the page
can. That page may then show that app in a frame, and nothing more.

The page engine's only way out is the proxy this is (desk.shut). It passes on what goes to an app named for a page
opened in this window and refuses the rest, so an app in a frame can't reach the web either."""
import html, http.client, json, re
from urllib.parse import urlsplit

from . import pages

HOSTS = ("127.0.0.1", "localhost")
AT = re.compile(r"https?://(?:127\.0\.0\.1|localhost):(?:\d{1,5}\b|['\"`]\s*\+|\$\{)")
FRAME = re.compile(r"<iframe\b|createElement\(\s*['\"]iframe", re.I)
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "proxy-connection", "te", "trailer", "transfer-encoding", "upgrade"}


def named(address):
    """The app at this address, as scheme, host and port. ValueError says what is wrong with it."""
    try:
        u = urlsplit(address.strip()); port = u.port
    except ValueError:
        u = port = None
    if not u or u.scheme != "http" or u.hostname not in HOSTS or not port or u.username is not None:
        raise ValueError(f"{address}: --app takes an app running on this machine, such as http://127.0.0.1:9174")
    return f"http://{u.hostname}:{port}"


def unnamed(path):
    """What a page nobody named an app for seems to show: an address of this machine in a page with a frame, or None."""
    if path.suffix.lower() not in pages.HTML or path.stat().st_size > pages.MOST_BYTES:
        return None
    text = path.read_text("utf-8", "replace")
    m = AT.search(text) if FRAME.search(text) else None
    return m and m[0].rstrip("'\"`+ ${")


def of(page):
    return json.loads(page["apps"] or "[]")


def nothing(h, status, words):
    body = f"<!doctype html><meta charset=utf-8><style>body{{font:16px/1.5 sans-serif;margin:2em;color:#777}}</style><p>{html.escape(words)}".encode()
    h.send_response(status); h.send_header("Content-Type", "text/html; charset=utf-8"); h.send_header("Content-Length", str(len(body)))
    h.send_header("Cache-Control", "no-store"); h.send_header("Connection", "close"); h.end_headers()
    h.close_connection = True
    if h.command != "HEAD":
        h.wfile.write(body)


def pass_on(h, sites):
    """Hand one request to the app it is for, and the answer back as it comes."""
    size = h.headers.get("Content-Length", "0")
    try:
        u = urlsplit(h.path); app = named(f"{u.scheme}://{u.netloc}")
    except ValueError:
        app = None
    if app not in sites.let_in() or not size.isdigit() or h.headers.get("Transfer-Encoding"):
        return nothing(h, 403, "Hotiron lets a page show only the app its agent named when handing it over.")
    drop = HOP | {n.strip().lower() for n in h.headers.get("Connection", "").split(",")}
    line = http.client.HTTPConnection(u.hostname, u.port, timeout=60)
    try:
        try:
            line.putrequest(h.command, (u.path or "/") + (f"?{u.query}" if u.query else ""), skip_host=True, skip_accept_encoding=True)
            for k, v in h.headers.items():
                if k.lower() not in drop:
                    line.putheader(k, v)
            line.endheaders(h.rfile.read(int(size)) or None)
            r = line.getresponse()
        except (OSError, http.client.HTTPException):
            return nothing(h, 502, f"Nothing is answering at {app}. The agent that made this page has to start its app again.")
        h.send_response_only(r.status, r.reason)
        for k, v in r.getheaders():
            if k.lower() not in HOP:
                h.send_header(k, v)
        h.send_header("Connection", "close"); h.end_headers()  # its end is the end of the answer, whatever length it gave
        h.close_connection = True
        while data := r.read1(1 << 16):
            h.wfile.write(data); h.wfile.flush()
    except http.client.HTTPException:
        h.close_connection = True  # the app went away part way through
    finally:
        line.close()
