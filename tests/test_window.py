"""The real window, worked with a real mouse and keyboard on a display of its own."""
import json, os, re, subprocess, sys, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig import ROOT, Rig

PAGES = ROOT / "tests/pages"
CLAUDE = {"CLAUDECODE": "1"}
PLAIN = "<!doctype html><title>Seeds</title><style>body{margin:60px;font:20px sans-serif}</style><h1 id='top'>Seeds</h1><p>Beans go in first.</p><p>Then the peas.</p>"


def island(path, name="report-notes"):
    m = re.search(r'id="%s"[^>]*>(.*?)</script' % name, path.read_text(), re.S)
    return json.loads(m[1]) if m and m[1].strip() else {}


def words(path):
    return [n["text"] for v in island(path).values() for n in v]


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
        self.r.click(left - 20, top + 70 + 10)
        self.r.type(text); self.r.key("ctrl+Return")

    def test_enter_sends_your_notes_to_the_agent_that_is_waiting(self):
        page = self.r.page("seeds.html", PLAIN)
        agent = self.r.listen("add", page, "--ask", "Right order?", "--wait", **CLAUDE)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.note(page, "p", "Peas first")
        self.r.until(lambda: words(page) == ["Peas first"], 5, "the note in the file")
        self.r.key("Return")
        out, _ = agent.communicate(timeout=10)
        self.assertEqual(agent.returncode, 0, out)
        self.assertIn("Peas first", out); self.assertIn(str(page), out)
        self.assertRegex(out, r"\[p-beans-go-in-first\] Beans go in first\.")
        self.assertIn("sent", self.r.cli("list")); self.assertNotIn("wl-copy", self.r.actions())
        self.assertEqual(self.r.complaints(), [])

    def test_a_brief_saves_itself_and_enter_sends_it(self):
        page = self.r.page("brief.html", copy=PAGES / "brief.html")
        agent = self.r.listen("add", page, "--wait", **CLAUDE)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.r.click(*[c + d for c, d in zip(self.r.where("#sec-finding .note-btn", page.name), (0, 4))])
        self.r.type("What about the east side"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["What about the east side"], 8, "the note in the file")
        self.r.key("Escape")
        self.r.until(lambda: not self.r.js("!!document.querySelector('dialog[open]')", page.name), 4, "the dialog shut")
        self.r.key("Return")
        out, _ = agent.communicate(timeout=12)
        self.assertIn("[sec-finding]", out); self.assertIn("What about the east side", out)
        self.assertEqual(self.r.complaints(), [])

    def test_an_older_page_with_notes_is_saved_into_its_file(self):
        page = self.r.page("kit.html", copy=PAGES / "kit.html")
        self.r.cli("add", page, **CLAUDE); self.r.start("open", page); self.up(page)
        self.r.click(*[c + d for c, d in zip(self.r.where("#colour .note-btn", page.name), (0, 4))])
        self.r.type("Grey please"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["Grey please"], 5, "the note in the file")
        self.r.key("Escape"); time.sleep(0.5); self.r.key("Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 5, "the clipboard")
        self.assertIn("Grey please", (self.r.dir / "clip").read_text())
        self.assertIn("Grey please", self.r.cli("news", **CLAUDE) or subprocess.run([ROOT / "bin/artifactory", "news"], cwd=page.parent, env=self.r.env, capture_output=True, text=True).stdout)

    def test_markdown_is_drawn_and_its_file_is_never_written(self):
        text = "---\na: 1\n---\n# Beds\n\nDig the *long* bed.\n\n<script>document.title='no'</script>\n<img src=x onerror=\"document.title='no'\">\n\n- [ ] dig\n"
        page = self.r.page("beds.md", text)
        self.r.cli("add", page, **CLAUDE); self.r.start("open", page)
        self.r.until(lambda: self.r.js("document.querySelector('main h1')?.textContent", "beds.md") == "Beds", 15, "the page"); time.sleep(0.7)
        self.assertEqual(self.r.js("document.title", "beds.md"), "Beds")
        x, y = self.r.where("main p", "beds.md"); self.r.click(x, y)
        left, top = self.r.js("(()=>{const r=document.querySelector('main p').getBoundingClientRect();return [r.x,r.y]})()", "beds.md")
        self.r.click(left - 20, top + 80); self.r.type("Both beds"); self.r.key("ctrl+Return"); time.sleep(0.6); self.r.key("Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 6, "the clipboard")
        self.assertIn("[L6] Dig the long bed.", (self.r.dir / "clip").read_text())
        self.assertEqual(page.read_text(), text)

    def test_enter_with_nothing_new_sends_nothing(self):
        page = self.r.page("seeds.html", PLAIN)
        agent = self.r.listen("add", page, "--wait", **CLAUDE); self.addCleanup(agent.wait); self.addCleanup(agent.kill)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.r.key("Return"); time.sleep(1.5)
        self.assertIsNone(agent.poll()); self.assertIn("new ", self.r.cli("list"))

    def test_a_page_cannot_send_or_reach_the_window(self):
        trap = PLAIN + """<a id=run href=run.desktop>x</a><script>
          for (const t of [document, window, document.body]) t.dispatchEvent(new KeyboardEvent('keydown', {key:'Enter', bubbles:true}));
          console.debug(JSON.stringify({what:'send'})); console.debug('{"what":"link","url":"file:///bin/sh"}');
          window.seen = [typeof artifactory, typeof qt];
          fetch('file:///etc/hostname').then(r => r.text()).then(t => window.read = t, () => window.read = 'refused');</script>"""
        page = self.r.page("trap.html", trap); (page.parent / "run.desktop").write_text("[Desktop Entry]\nExec=xdg-open bad\n")
        agent = self.r.listen("add", page, "--wait", **CLAUDE); self.addCleanup(agent.wait); self.addCleanup(agent.kill)
        time.sleep(1); self.r.start("open", page); self.up(page)
        self.note(page, "p", "hello"); self.r.until(lambda: words(page), 5, "the note")
        time.sleep(1.2)
        self.assertIsNone(agent.poll(), "a page sent the notes by itself")
        self.assertEqual(self.r.js("window.seen", page.name), ["undefined", "undefined"]); self.assertEqual(self.r.js("window.read", page.name), "refused")
        self.r.click(*[c + d for c, d in zip(self.r.where("#run", page.name), (0, 4))]); time.sleep(0.8)
        self.assertEqual(self.r.actions().strip(), "")

    def test_links_open_where_they_belong(self):
        two = self.r.page("two.html", "<title>Second page</title><p>two")
        page = self.r.page("one.html", PLAIN + f"<p><a id=web href='https://example.org/a?b=1'>w</a></p><p><a id=near href='two.html'>n</a></p>")
        self.r.start("open", page); self.up(page)
        self.r.click(*[c + d for c, d in zip(self.r.where("#web", page.name), (0, 4))])
        self.r.until(lambda: "https://example.org/a?b=1" in self.r.actions(), 5, "the browser")
        self.r.click(*[c + d for c, d in zip(self.r.where("#near", page.name), (0, 4))])
        self.up(two); self.assertEqual(self.r.js("document.title", "two.html"), "Second page")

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
        self.r.type("alpha"); time.sleep(0.6); self.r.key("Return"); self.up(a)
        self.r.key("ctrl+d"); self.r.until(lambda: "Alpha" not in self.r.cli("list"), 5, "done"); self.up(b)
        self.r.key("ctrl+z"); self.r.until(lambda: "Alpha" in self.r.cli("list"), 5, "undone")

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


if __name__ == "__main__":
    unittest.main()
