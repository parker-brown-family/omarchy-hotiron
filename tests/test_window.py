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
        self.r.click(left - 18, top + self.r.top(page.name) + 10)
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
        self.r.click(*self.r.where("#sec-finding .note-btn", page.name))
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
        self.r.click(*self.r.where("#colour .note-btn", page.name))
        self.r.type("Grey please"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["Grey please"], 5, "the note in the file")
        self.r.key("Escape"); time.sleep(0.5); self.r.key("Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 5, "the clipboard")
        self.assertIn("Grey please", (self.r.dir / "clip").read_text())
        self.assertIn("Grey please", self.r.cli("news", **CLAUDE) or subprocess.run([ROOT / "bin/artifactory", "news"], cwd=page.parent, env=self.r.env, capture_output=True, text=True).stdout)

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
        if os.environ.get("SHOTS"): self.r.shot(Path(os.environ["SHOTS"]) / "artifactory.png")
        self.r.type("Too fast"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page), 6, "the note in the file")
        self.assertRegex(words(page)[0], r"^\[film\.mp4 0:0[12]\.\d\d–0:0[34]\.\d\d; still 0:0[2-4]\.\d\d\] Too fast$")
        self.r.key("Escape")
        self.r.until(lambda: not js("!!document.querySelector('.fwd-stage,dialog[open]')"), 4, "the page back as it was")
        self.r.key("Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 5, "the notes sent")
        self.assertRegex((self.r.dir / "clip").read_text(), r"film\.mp4 0:0")
        self.assertEqual(self.r.complaints(), [])

    def test_markdown_is_drawn_and_its_file_is_never_written(self):
        text = "---\na: 1\n---\n# Beds\n\nDig the *long* bed.\n\n<script>document.title='no'</script>\n<img src=x onerror=\"document.title='no'\">\n\n- [ ] dig\n"
        page = self.r.page("beds.md", text)
        self.r.cli("add", page, **CLAUDE); self.r.start("open", page)
        self.r.until(lambda: self.r.js("document.querySelector('main h1')?.textContent", "beds.md") == "Beds", 15, "the page"); time.sleep(0.7)
        self.assertEqual(self.r.js("document.title", "beds.md"), "Beds")
        x, y = self.r.where("main p", "beds.md"); self.r.click(x, y)
        left, top = self.r.js("(()=>{const r=document.querySelector('main p').getBoundingClientRect();return [r.x,r.y]})()", "beds.md")
        self.r.click(left - 18, top + self.r.top("beds.md") + 10); self.r.type("Both beds"); self.r.key("ctrl+Return"); time.sleep(0.6); self.r.key("Return")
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
        agent = subprocess.Popen(["bash", "-c", f"'{ROOT}/bin/artifactory' add '{page}' --wait; true"], env={**self.r.env, **CLAUDE}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        time.sleep(1.5); agent.kill(); out, err = agent.communicate(timeout=6)
        self.assertIn("artifactory news", err)

    def test_links_open_where_they_belong(self):
        two = self.r.page("two.html", "<title>Second page</title><p>two")
        page = self.r.page("one.html", PLAIN + f"<p><a id=web href='https://example.org/a?b=1'>w</a></p><p><a id=near href='two.html'>n</a></p>")
        self.r.start("open", page); self.up(page)
        self.r.click(*self.r.where("#web", page.name))
        self.r.until(lambda: "https://example.org/a?b=1" in self.r.actions(), 5, "the browser")
        self.r.click(*self.r.where("#near", page.name))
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
        self.up(b); self.r.key("slash"); self.r.type("alpha"); time.sleep(0.6); self.r.key("Return"); self.up(a)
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
