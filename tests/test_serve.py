"""What a page may and may not get, asked the way a browser asks."""
import http.client, json, os, sys, tempfile, threading, unittest
from pathlib import Path
from urllib.parse import quote, urlsplit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron.desk import Desk


class Serve(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        os.environ["XDG_STATE_HOME"], self.dir = d.name + "/state", Path(d.name) / "site"
        (self.dir / "in").mkdir(parents=True); (self.dir / "out").mkdir()
        for f, b in {"in/page.html": b"<title>P</title><img src='file:///x/y.png'>", "in/a.png": b"png", "in/a.mp3": bytes(range(200)), "in/data.json": b"{}", "out/b.png": b"png2", "out/key.txt": b"secret", "out/s.html": b"<p>s"}.items():
            (self.dir / f).write_bytes(b)
        self.desk = Desk(); self.addCleanup(self.desk.http.server_close)
        threading.Thread(target=self.desk.http.serve_forever, daemon=True).start(); self.addCleanup(self.desk.http.shutdown)
        self.id = self.desk.store.add(self.dir / "in/page.html")["id"]
        self.url = self.desk.open(self.id)["url"]; self.host = urlsplit(self.url).netloc

    def get(self, path, dest, site="same-origin", host=None, method="GET", body=None, **h):
        c = http.client.HTTPConnection("127.0.0.1", self.desk.http.server_port, timeout=5); self.addCleanup(c.close)
        c.request(method, path if path.startswith("/.") else quote(str(self.dir / path)), body, {"Host": host or self.host, **({"Sec-Fetch-Dest": dest, "Sec-Fetch-Site": site} if dest else {}), **{k.replace("_", "-"): v for k, v in h.items()}})
        r = c.getresponse(); r.text = r.read(); return r

    def test_the_page_and_what_is_beside_it(self):
        r = self.get("in/page.html", "document", "none")
        self.assertEqual((r.status, r.text), (200, b"<title>P</title><img src='/x/y.png'>"))
        self.assertEqual(self.get("in/a.png", "image").status, 200)

    def test_sound_can_be_sought(self):
        r = self.get("in/a.mp3", "audio", Range="bytes=10-19")
        self.assertEqual((r.status, r.text, r.getheader("Content-Range")), (206, bytes(range(10, 20)), "bytes 10-19/200"))
        self.assertEqual(self.get("in/a.mp3", "audio", Range="bytes=-5").text, bytes(range(195, 200)))
        self.assertEqual(self.get("in/a.mp3", "audio", Range="bytes=900-").status, 416)

    def test_a_script_reads_nothing_of_yours(self):
        for path, dest in (("out/key.txt", "empty"), ("in/data.json", "empty"), ("in/data.json", "script"), ("in/data.json", "json"), ("out/b.png", "empty"), ("out/key.txt", "image"), ("out/key.txt", "style"), ("out/key.txt", "script"), ("out/key.txt", "document"), ("out/key.txt", "serviceworker"), ("out/key.txt", None)):
            self.assertEqual(self.get(path, dest).status, 404, (path, dest))
        self.assertEqual(self.get("in/a.mp3", "empty").status, 200, "its own sounds, for a page that draws them")

    def test_what_is_elsewhere_is_shown_but_not_readable(self):
        r = self.get("out/b.png", "image"); to = urlsplit(r.getheader("Location"))
        self.assertEqual((r.status, to.netloc[:2]), (307, "q."))
        r = self.get("out/b.png", "image", "same-site", to.netloc)
        self.assertEqual((r.status, r.getheader("Access-Control-Allow-Origin")), (200, None))

    def test_every_frame_has_an_address_of_its_own(self):
        one, two = (urlsplit(self.get("out/s.html", "iframe").getheader("Location")).netloc for _ in range(2))
        self.assertNotEqual(one, two); self.assertNotIn(self.host, (one, two))
        self.assertEqual(self.get("out/s.html", "iframe", "same-site", one).status, 200)
        self.assertEqual(self.get("out/key.txt", "iframe", "same-origin", one).status, 307, "a frame can't bring another file to its own address")

    def test_other_websites_and_made_up_hosts_get_nothing(self):
        self.assertEqual(self.get("in/a.png", "image", "cross-site").status, 404)
        self.assertEqual(self.get("in/page.html", "document", "cross-site").status, 404)
        for host in ("127.0.0.1", "evil.example", self.host.replace(self.host[2:6], "0000"), "x" + self.host):
            self.assertEqual(self.get("in/page.html", "document", "none", host).status, 404, host)

    def test_an_older_look_at_the_page_cannot_undo_a_newer_one(self):
        nonce = self.desk.docs[self.id]["at"][0]
        def look(n, *words, nonce=nonce):
            self.desk.pull(self.id, {"at": [nonce, n], "label": "page.html", "anchors": [{"nid": "h", "title": "H"}],
                                     "notes": {"h": [{"text": w, "title": "H", "ts": "t"} for w in words]} if words else {}})
            return [n["text"] for n in self.desk.store.notes_of(self.desk.store.get(self.id))[0].get("h", [])]
        self.assertEqual(look(2, "a", "b"), ["a", "b"]); self.assertEqual(look(1, "a"), ["a", "b"])
        self.desk.open(self.id); self.assertEqual(look(9), ["a", "b"], "from before it was loaded again")

    def test_only_the_window_can_act(self):
        ui, body = f"/ui/{self.desk.ui}/act", json.dumps({"do": "done", "id": self.id})
        def post(path, host, **h):
            c = http.client.HTTPConnection("127.0.0.1", self.desk.http.server_port, timeout=5); self.addCleanup(c.close)
            c.request("POST", path, body, {"Host": host, **h}); return c.getresponse().status
        here = urlsplit(self.desk.origin).netloc
        self.assertEqual(post(ui, here, Origin="http://" + self.host), 404)
        self.assertEqual(post(ui, self.host), 404); self.assertEqual(post("/ui/guess/act", here), 404)
        self.assertEqual(self.desk.store.get(self.id)["status"], "new")
        self.assertEqual(post(f"/ui/{self.desk.ticket}/act", here), 404, "the ticket in the window's arguments can't act")
        def hello():
            c = http.client.HTTPConnection("127.0.0.1", self.desk.http.server_port, timeout=5); self.addCleanup(c.close)
            c.request("GET", f"/ui/{ticket}/hello", headers={"Host": here}); r = c.getresponse(); return r.status, r.read()
        import subprocess, types
        ticket = self.desk.ticket; other = subprocess.Popen(["sleep", "60"]); self.addCleanup(other.wait); self.addCleanup(other.kill)
        self.desk.child = other; self.assertNotEqual(hello()[0], 200, "another program read the ticket in the window's arguments")
        self.assertEqual(self.desk.ticket, ticket, "and the window itself can still use it")
        self.desk.child = types.SimpleNamespace(pid=os.getpid()); first = hello(); self.assertEqual(first[0], 200); self.assertIn(self.desk.ui.encode(), first[1])
        self.assertNotEqual(hello()[0], 200, "the ticket works once")
        self.assertEqual(post(ui, here), 200); self.assertEqual(self.desk.store.get(self.id)["status"], "done")


if __name__ == "__main__":
    unittest.main()
