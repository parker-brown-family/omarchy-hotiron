"""What only Wayland shows: the desktop Hotiron runs on, not the X display the other tests use.

A private headless sway with no screen, driven by a pretend mouse through the virtual-pointer protocol. Nothing here
can reach the desktop: sway gets its own runtime folder and is never told the desktop's display.
"""
import json, os, re, shutil, subprocess, tempfile, time, unittest
from pathlib import Path
import still  # nothing here reaches the desktop
from rig import Rig, ROOT

HERE = Path(__file__).parent / "wayland"
CHROMIUM = next(filter(None, map(shutil.which, ("chromium", "google-chrome-stable"))), None)
NEEDS = ("sway", "swaymsg", "gcc", "wayland-scanner", "pkg-config", "ffmpeg")


@unittest.skipUnless(all(shutil.which(c) for c in NEEDS), "needs " + ", ".join(NEEDS))
class Wayland(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="hotiron-wl-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / "run").mkdir(mode=0o700)
        xml = HERE / "wlr-virtual-pointer-unstable-v1.xml"
        subprocess.run(["wayland-scanner", "client-header", xml, self.d / "vp.h"], check=True)
        subprocess.run(["wayland-scanner", "private-code", xml, self.d / "vp.c"], check=True)
        flags = subprocess.run(["pkg-config", "--cflags", "--libs", "wayland-client"], capture_output=True, text=True, check=True).stdout.split()
        subprocess.run(["gcc", "-O1", "-o", self.d / "vptr", HERE / "vptr.c", self.d / "vp.c", "-I", self.d, *flags], check=True)
        (self.d / "sway.conf").write_text("output HEADLESS-1 resolution 1920x1200 position 0 0\nxwayland disable\ndefault_border none\nfocus_follows_mouse no\n")
        self.base = {"HOME": os.environ["HOME"], "PATH": os.environ["PATH"], "LANG": "C.UTF-8", "XDG_RUNTIME_DIR": str(self.d / "run")}
        self.sway = self.spawn(["sway", "-c", self.d / "sway.conf"], "sway", WLR_BACKENDS="headless", WLR_LIBINPUT_NO_DEVICES="1", WLR_RENDERER="pixman")
        for _ in range(100):
            if (self.d / "run/wayland-1").exists() and list((self.d / "run").glob("sway-ipc.*.sock")):
                break
            time.sleep(0.1)
        self.wl = str(self.d / "run/wayland-1")
        self.fifo = str(self.d / "vptr.fifo")
        self.spawn([self.d / "vptr", self.fifo, "1920", "1200"], "vptr", WAYLAND_DISPLAY=self.wl)
        for _ in range(50):
            if Path(self.fifo).exists():
                break
            time.sleep(0.1)
        self.r = Rig(size="960x1200")
        self.addCleanup(self.r.stop)  # runs before sway goes: the window never outlives its screen
        self.r.env.pop("DISPLAY")
        self.r.env.update(QT_QPA_PLATFORM="wayland", WAYLAND_DISPLAY=self.wl)

    def spawn(self, args, name, **env):
        p = subprocess.Popen([str(a) for a in args], env={**self.base, **env}, stdout=open(self.d / f"{name}.log", "w"), stderr=subprocess.STDOUT, start_new_session=True)
        def stop():
            try:
                os.killpg(p.pid, 15); p.wait(5)
            except (OSError, subprocess.TimeoutExpired):
                os.killpg(p.pid, 9)
        self.addCleanup(stop)
        return p

    def windows(self):
        sock = str(next((self.d / "run").glob("sway-ipc.*.sock")))
        out, tree = [], json.loads(subprocess.run(["swaymsg", "-s", sock, "-r", "-t", "get_tree"], capture_output=True, text=True).stdout)
        def walk(n):
            if n.get("pid"):
                out.append((n.get("name") or "", n["rect"]))
            for k in n.get("nodes", []) + n.get("floating_nodes", []):
                walk(k)
        walk(tree)
        return out

    def send(self, line):
        with open(self.fifo, "w") as f:
            f.write(line + "\n")

    def test_a_film_dragged_out_reaches_another_program_with_its_path(self):
        # On Wayland the other program is told what a drag carries the moment it starts. It was told "undefined".
        pages = self.r.dir / "pages"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=2:s=320x180", "-c:v", "libx264", "-pix_fmt", "yuv420p", pages / "f.mp4"], check=True)
        page = self.r.page("film.html", "<!doctype html><title>Film</title><style>body{margin:40px}video{width:500px;height:300px;display:block}</style><video id=f controls src=f.mp4></video>")
        target = self.d / "drop.qml"
        target.write_text('import QtQuick\nimport QtQuick.Window\nWindow { visible: true; title: "Target"; color: "#335"; DropArea { anchors.fill: parent; '
                          'onEntered: function(e) { e.accept(Qt.CopyAction) } onDropped: function(e) { console.log("GOT " + e.getDataAsString("text/uri-list").trim() + " PLAIN " + e.getDataAsString("text/plain")); e.accept(Qt.CopyAction) } } }')
        self.r.app = subprocess.Popen([ROOT / "bin/hotiron", "open", page], env=self.r.env, stdout=open(self.r.dir / "out", "w"), stderr=subprocess.STDOUT)
        self.r.until(lambda: any(n == "Hotiron" for n, _ in self.windows()), 30, "the window")
        self.r.until(lambda: self.r.js("document.querySelector('#f') && document.querySelector('#f').readyState >= 1", "film.html"), 30, "the film")
        self.spawn(["/usr/lib/qt6/bin/qml", target], "target", QT_QPA_PLATFORM="wayland", WAYLAND_DISPLAY=self.wl, QT_FORCE_STDERR_LOGGING="1")
        self.r.until(lambda: any(n == "Target" for n, _ in self.windows()), 20, "the other program")
        time.sleep(1)
        win = dict(self.windows())
        h, t = win["Hotiron"], win["Target"]
        g = self.r.js("(()=>{const e=document.querySelector('#f').getBoundingClientRect();return [e.x+e.width/2,e.y+e.height/3,innerWidth,innerHeight]})()", "film.html")
        a = (int(h["x"] + (h["width"] - g[2]) / 2 + g[0]), int(h["y"] + h["height"] - 44 - g[3] + g[1]))
        b = (t["x"] + t["width"] // 2, t["y"] + t["height"] // 2)
        self.send(f"move {a[0]} {a[1]}"); time.sleep(.4); self.send("press"); time.sleep(.3)
        for i in range(1, 21):
            self.send(f"move {int(a[0] + (b[0] - a[0]) * i / 20)} {int(a[1] + (b[1] - a[1]) * i / 20)}"); time.sleep(.06)
        time.sleep(.4); self.send(f"move {b[0] + 3} {b[1] + 3}"); time.sleep(.3); self.send("release")
        got = self.d / "target.log"
        # Read as offered: a Qt target would ask the desktop's file portal first, and this private seat has none.
        self.r.until(lambda: "GOT " in got.read_text(), 8, "a drop in the other program")
        # Qt swaps the address for its portal's key on the way; the path beside it comes as sent. It used to be "undefined" and nothing.
        self.assertRegex(got.read_text(), r"GOT (?!undefined )\S+ PLAIN /\S*/pages/f\.mp4\n")
        self.assertEqual(self.r.complaints(), [])

    @unittest.skipUnless(CHROMIUM, "needs a Chromium browser")
    def test_an_open_pdf_is_dragged_into_a_browser_s_upload_box_and_onto_a_page(self):
        # Parker, 2026-12-30: an open PDF dragged "into a browser (x post, resume upload, telegram chat, email window)".
        subprocess.run(["magick", "-size", "300x400", "xc:#c02020", self.r.dir / "pages/my plan.pdf"], check=True)
        page = self.r.page("one.html", "<!doctype html><title>One</title><body style='margin:60px'><p><a id=pdf href='my plan.pdf'>the PDF</a></p>")
        site = self.d / "upload.html"
        site.write_text("""<!doctype html><title>Upload</title><style>body{margin:0}input,div{display:block;box-sizing:border-box;width:100%;height:45vh;background:#ccd}</style><input type=file id=f><div id=z>drop</div><script>
          const say = async (how, f) => document.title = `${how} ${f.name} ${f.type} ${(await f.slice(0, 5).text())}`;
          f.onchange = () => say('BOX', f.files[0]); z.ondragover = e => e.preventDefault(); z.ondrop = e => { e.preventDefault(); say('PAGE', e.dataTransfer.files[0]); };</script>""")
        self.r.app = subprocess.Popen([ROOT / "bin/hotiron", "open", page], env=self.r.env, stdout=open(self.r.dir / "out", "w"), stderr=subprocess.STDOUT)
        self.r.until(lambda: any(n == "Hotiron" for n, _ in self.windows()), 30, "the window")
        self.r.until(lambda: self.r.js("document.readyState", page.name) == "complete", 30, "the page")
        self.spawn([CHROMIUM, "--ozone-platform=wayland", "--no-first-run", "--disable-gpu", "--disable-extensions", "--password-store=basic", f"--user-data-dir={self.d}/browser", f"--app={site.as_uri()}"], "browser", WAYLAND_DISPLAY=self.wl)
        titled = lambda word: next((n for n, _ in self.windows() if n.startswith(word)), None)
        self.r.until(lambda: titled("Upload"), 30, "the browser"); time.sleep(1.5)
        win = dict(self.windows()); h, t = win["Hotiron"], next(r for n, r in self.windows() if n.startswith("Upload"))
        g = self.r.js("(()=>{const e=document.querySelector('#pdf').getBoundingClientRect();return [e.x+e.width/2,e.y+e.height/2,innerWidth,innerHeight]})()", page.name)
        a = (int(h["x"] + (h["width"] - g[2]) / 2 + g[0]), int(h["y"] + h["height"] - 44 - g[3] + g[1]))
        self.send(f"move {a[0]} {a[1]}"); time.sleep(.4); self.send("press"); time.sleep(.1); self.send("release"); time.sleep(3)
        for part, wants in ((.25, "BOX"), (.72, "PAGE")):
            a, b = (h["x"] + h["width"] // 2, h["y"] + h["height"] // 2), (t["x"] + t["width"] // 2, int(t["y"] + t["height"] * part))
            self.send(f"move {a[0]} {a[1]}"); time.sleep(.4); self.send("press"); time.sleep(.3)
            for i in range(1, 21): self.send(f"move {int(a[0] + (b[0] - a[0]) * i / 20)} {int(a[1] + (b[1] - a[1]) * i / 20)}"); time.sleep(.05)
            time.sleep(.4); self.send(f"move {b[0] + 3} {b[1] + 3}"); time.sleep(.3)
            if os.environ.get("SHOTS"): subprocess.run(["grim", "-c", Path(os.environ["SHOTS"]) / f"dragged-{wants}.png"], env={**self.base, "WAYLAND_DISPLAY": self.wl})
            self.send("release")
            self.assertEqual(self.r.until(lambda: titled(wants), 8, f"the PDF in the browser ({wants})"), f"{wants} my plan.pdf application/pdf %PDF-")
        self.assertEqual(self.r.complaints(), [])

    def test_a_card_that_gives_the_window_nowhere_to_draw_leaves_it_drawn_without_the_card(self):
        # 2026-12-22: a painting job had filled the graphics card and Hotiron closed. A drawing library that isn't there
        # fails the window in the same place, without filling a card that other programs share.
        page = self.r.page("seeds.html", "<!doctype html><title>Seeds</title><body style='background:#c00'><p>Beans</p></body>")
        self.r.env["__EGL_VENDOR_LIBRARY_FILENAMES"] = "/nowhere/egl.json"
        self.r.app = subprocess.Popen([ROOT / "bin/hotiron", "open", page], env=self.r.env, stdout=open(self.r.dir / "out", "w"), stderr=subprocess.STDOUT)
        said = lambda: "".join(f.read_text() for f in (self.r.dir / "out", self.r.dir / "state/hotiron/window.log") if f.exists())
        self.r.until(lambda: "opening it again without the card" in said(), 30, "the window giving up on the card")
        self.assertIn("the window cannot draw", said())
        self.r.until(lambda: any(n == "Hotiron" for n, _ in self.windows()), 30, "the window again")
        self.r.until(lambda: self.r.js("document.readyState", "seeds.html") == "complete", 30, "the page it was on")
        time.sleep(3); shot = self.d / "shot.png"
        subprocess.run(["grim", shot], env={**self.base, "WAYLAND_DISPLAY": self.wl}, check=True)
        if os.environ.get("SHOTS"): shutil.copy(shot, Path(os.environ["SHOTS"]) / "without-the-card.png")
        x = dict(self.windows())["Hotiron"]
        seen = subprocess.run(["magick", shot, "-format", f"%[hex:p{{{x['x'] + x['width'] // 2},{x['y'] + x['height'] * 2 // 3}}}]", "info:"], capture_output=True, text=True).stdout
        self.assertRegex(seen, r"^C[A-F]0[0-4]0[0-4]", "the page's red is on the screen, not only open")
        self.assertIsNone(self.r.app.poll()); self.assertNotIn("notify-send", self.r.actions())


if __name__ == "__main__":
    unittest.main()
