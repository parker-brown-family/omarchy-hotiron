"""Reading with a hand: the real window, a pretend camera that plays a film of a hand, and a stand-in for dictation."""
import hashlib, io, json, os, re, shutil, socket, sqlite3, subprocess, sys, tarfile, tempfile, threading, time, unittest, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "lib")]
import still  # nothing here reaches the desktop
from hotiron import hands
from rig import ROOT, Rig, hands_here
from test_window import CLAUDE, PAGES, island, words

ROWS = "<!doctype html><title>Seeds</title><style>body{margin:60px;font:20px/1.5 sans-serif}p{margin:0 0 26px}</style><h1 id=top>Seeds</h1>" + "".join(f"<p id=r{i}>Row {i}. Beans go in first, then the peas, and the string goes up before either of them needs it. Leave a hand between each.</p>" for i in range(40))


class Meaning(unittest.TestCase):
    def test_what_a_hand_means(self):
        r = subprocess.run(["node", "--test", ROOT / "tests/hands/signs.mjs"], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:])


class Files(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        p = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": d.name}); p.start(); self.addCleanup(p.stop)

    def serve(self, package, model):
        """The two downloads, from made-up bytes, with the sizes and hashes that go with what was promised."""
        tar = io.BytesIO()
        with tarfile.open(fileobj=tar, mode="w:gz") as t:
            for n, b in package.items():
                i = tarfile.TarInfo("package/" + n); i.size = len(b); t.addfile(i, io.BytesIO(b))
        tar = tar.getvalue(); sha = lambda b: hashlib.sha256(b).hexdigest()
        files = {**{n: sha(b) for n, b in package.items()}, "gesture_recognizer.task": sha(b"model")}
        for k, v in {"FILES": files, "PACKAGE": ("http://a", len(tar), sha(tar)), "MODEL": ("http://b", 5, sha(b"model"))}.items():
            p = mock.patch.object(hands, k, v); p.start(); self.addCleanup(p.stop)
        p = mock.patch.object(urllib.request, "urlopen", lambda r, timeout: io.BytesIO(tar if r.full_url == "http://a" else model)); p.start(); self.addCleanup(p.stop)

    def test_the_recogniser_is_put_in_place_only_when_every_byte_is_right(self):
        self.serve({"vision_bundle.mjs": b"js", "wasm/x.wasm": b"wasm"}, b"model")
        hands.fetch(); self.assertTrue(hands.ready()); self.assertEqual((hands.folder() / "wasm/x.wasm").read_bytes(), b"wasm")

    def test_a_wrong_byte_leaves_nothing_behind(self):
        for wrong in (b"mudel", b"mode", b"model and more"):
            self.serve({"vision_bundle.mjs": b"js"}, wrong)
            with self.assertRaises(ValueError): hands.fetch()
            self.assertFalse(hands.ready()); self.assertEqual([f for f in self.dir.rglob("*") if f.is_file()], [])


NO = ("NotAllowedError", "AbortError")  # how the engine words a refusal, alone and when several are asked at once


@unittest.skipUnless(hands_here(), "the hand recogniser was never fetched here: press Ctrl+H in Hotiron once")
class Window(unittest.TestCase):
    def up(self, film, text=ROWS, name="seeds.html", copy=None, say="Peas before beans", **how):
        self.r = r = Rig(film=film, **how); self.addCleanup(r.stop)
        if say: (r.dir / "words").write_text(say + "\n")
        self.page = r.page(name, text, copy=copy)
        self.agent = r.listen("add", self.page, "--wait", **CLAUDE); self.addCleanup(self.agent.wait); self.addCleanup(self.agent.kill)
        time.sleep(1); r.start("open", self.page)
        r.until(lambda: r.js("document.readyState", name) == "complete", 20, name); time.sleep(.8)
        return r

    def hands_on(self, voice=True):
        self.r.key("ctrl+h", *["ctrl+m"] * voice); self.r.until(lambda: self.r.js("!!document.querySelector('video').srcObject", "http://h."), 40, "the camera")

    def nothing_sent(self):
        self.assertIsNone(self.agent.poll(), "a hand sent the notes"); self.assertNotIn("wl-copy", self.r.actions())
        with sqlite3.connect(f"file:{self.r.dir}/state/hotiron/stack.db?mode=ro", uri=True) as db: self.assertEqual(db.execute("select count(*) from sends").fetchone(), (0,))
        self.assertEqual(self.r.complaints(), [])

    def test_a_pinch_and_a_pull_scroll_the_page(self):
        r = self.up("scroll"); self.hands_on()
        r.until(lambda: r.js("scrollY+''", self.page.name) not in ("0", None), 45, "the scroll"); time.sleep(3)
        self.assertGreater(float(r.js("scrollY+''", self.page.name)), 300)
        self.assertEqual(island(self.page), {}); self.assertNotIn("record", r.actions()); self.nothing_sent()

    def test_a_passage_is_chosen_and_a_spoken_note_lands_in_the_file(self):
        r = self.up("note"); self.hands_on()
        r.until(lambda: "record start" in r.actions(), 45, "dictation"); self.assertEqual(words(self.page), [])
        r.until(lambda: words(self.page), 45, "the note in the file")
        (where, [note]), = island(self.page).items()
        self.assertRegex(where, r"^r\d$"); self.assertEqual(note["text"], "Peas before beans")
        self.assertIn("record stop --wait", r.actions()); self.assertNotIn("record cancel", r.actions())
        self.assertEqual(list((r.dir / "run/hotiron").glob("said-*")), [], "the words were left lying about")
        time.sleep(1); self.nothing_sent()
        r.key("ctrl+shift+Return")
        self.assertIn("Peas before beans", self.agent.communicate(timeout=10)[0])

    def test_a_thumb_down_drops_the_note_and_stops_listening(self):
        r = self.up("drop"); self.hands_on()
        r.until(lambda: "record cancel" in r.actions(), 45, "the microphone let go"); time.sleep(1.5)
        self.assertEqual(words(self.page), []); self.assertNotIn("record stop", r.actions()); self.nothing_sent()

    def test_a_resting_hand_a_cup_a_wave_and_a_pen_do_nothing(self):
        r = self.up("desk"); self.hands_on(); time.sleep(18)
        self.assertEqual(r.js("scrollY+''", self.page.name), "0"); self.assertEqual(words(self.page), [])
        self.assertNotIn("record", r.actions()); self.nothing_sent()

    def test_a_brief_and_an_older_page_take_a_spoken_note_through_their_own_buttons(self):
        for name in ("brief.html", "kit.html"):
            with self.subTest(name):
                r = self.up("note", name=name, copy=PAGES / name, text=None); self.hands_on()
                r.until(lambda: words(self.page), 45, "the note in the file")
                self.assertEqual(words(self.page), ["Peas before beans"]); self.nothing_sent()
                self.assertFalse(r.js("!!document.querySelector('dialog[open]')", name)); r.stop()

    def test_nothing_heard_and_a_busy_dictation_leave_the_note_to_be_typed(self):
        r = self.up("note"); (r.dir / "dictation").write_text("recording"); self.hands_on()
        r.until(lambda: "voxtype status" in r.actions(), 45, "the question"); time.sleep(2)
        self.assertNotIn("record", r.actions(), "somebody's own dictation was touched")
        r.type("Typed instead"); r.key("ctrl+Return")
        r.until(lambda: words(self.page) == ["Typed instead"], 5, "the typed note"); self.nothing_sent()

    def test_another_page_opened_mid_sentence_loses_no_words(self):
        r = self.up("note"); other = r.page("other.html", "<!doctype html><title>Other</title><p>Another page."); self.hands_on()
        r.until(lambda: "record start" in r.actions(), 45, "dictation"); r.cli("open", other)
        r.until(lambda: "record stop" in r.actions(), 10, "the microphone let go"); time.sleep(1)
        self.assertEqual((words(self.page), words(other)), ([], [])); r.key("Escape"); r.cli("open", self.page); time.sleep(1); r.key("ctrl+Return")
        r.until(lambda: words(self.page) == ["Peas before beans"], 8, "what was said, in the note it was said for"); self.nothing_sent()

    def test_a_page_that_stalls_does_not_leave_the_hand_dead(self):
        r = self.up("note", ROWS + "<script>addEventListener('DOMContentLoaded',()=>setInterval(()=>{const t=Date.now();while(Date.now()-t<400);},1300))</script>"); self.hands_on()
        r.until(lambda: "record start" in r.actions(), 45, "dictation")

    def test_escape_turns_the_camera_off_whatever_the_page_does_with_it(self):
        r = self.up("note", ROWS + "<script>addEventListener('keydown',e=>{if(e.key==='Escape'){window.got=1;e.preventDefault();e.stopImmediatePropagation()}},true)</script>"); self.hands_on()
        where = r.js("location.origin", "http://h."); self.assertTrue(where)
        r.until(lambda: "record start" in r.actions(), 45, "dictation"); r.key("Escape"); time.sleep(1.2)
        self.assertIsNone(r.js("1+1", "http://h."), "the camera view is still there"); self.assertIsNone(r.js("window.got||null", self.page.name))
        self.assertIn("record stop", r.actions(), "the microphone was left open"); self.assertEqual(words(self.page), [])
        host = where.removeprefix("http://"); c = __import__("http.client").client.HTTPConnection("127.0.0.1", int(host.split(":")[1])); self.addCleanup(c.close)
        c.request("GET", "/", headers={"Host": host, "Sec-Fetch-Dest": "document", "Sec-Fetch-Site": "none"}); self.assertEqual(c.getresponse().status, 404)
        r.key("ctrl+Return"); r.until(lambda: words(self.page) == ["Peas before beans"], 5, "what was said, still in the open note"); self.nothing_sent()

    def test_nothing_is_fetched_until_the_person_says_so(self):
        r = self.up("note"); cache = r.dir / "cache"; (cache / "hotiron").rename(cache / "squid-ivy")  # as if only Squid Ivy had it
        r.key("ctrl+h"); time.sleep(1.5); self.assertFalse((cache / "hotiron").exists()); self.assertIsNone(r.js("1+1", "http://h."))
        r.key("Escape"); time.sleep(.5); r.key("ctrl+h"); time.sleep(.8); r.key("Return")
        r.until(lambda: r.js("!!window.eye", "http://h."), 10, "the camera view"); self.assertTrue((cache / "hotiron/hands/complete").exists())

    def test_a_note_is_typed_while_the_microphone_stays_off(self):
        r = self.up("note"); self.hands_on(voice=False)
        r.until(lambda: self.box(), 45, "the open note"); r.type("Typed, then kept by a thumb")
        r.until(lambda: words(self.page), 45, "the note in the file")
        self.assertEqual(words(self.page), ["Typed, then kept by a thumb"]); self.assertNotIn("voxtype", r.actions()); self.nothing_sent()

    def box(self):
        """A note is open: the ground steps back from the passage and the keyboard is in the note, not in the page."""
        return self.r.js("document.activeElement.tagName", self.page.name) == "HOTIRON-NOTES"

    def test_the_camera_and_the_microphone_are_off_each_time_until_asked_for(self):
        r = self.up("note"); r.key("ctrl+m"); time.sleep(1)
        self.assertIsNone(r.js("1+1", "http://h."), "the camera was on by itself")
        self.hands_on(); r.until(lambda: "record start" in r.actions(), 45, "dictation, asked for"); r.key("Escape"); time.sleep(1.5); r.key("Escape")
        (r.dir / "actions").write_text(""); self.hands_on(voice=False)
        r.until(self.box, 45, "the open note"); time.sleep(1); self.assertNotIn("voxtype", r.actions(), "the microphone was still allowed from last time")
        r.key("ctrl+m"); r.until(lambda: "record start" in r.actions(), 5, "dictation into the open note")
        r.key("ctrl+m"); r.until(lambda: "record stop" in r.actions(), 5, "the microphone let go"); self.nothing_sent()

    def test_no_gesture_sends_whatever_the_camera_view_says(self):
        code = re.sub(r"//[^\n]*", "", "".join((ROOT / f).read_text() for f in ("window/Hands.qml", "web/hands/eye.js", "web/hands/signs.js")))
        self.assertNotRegex(code, r"win\.(send|goToAgent|closeSent|sent)\b|['\"](send|go)['\"]")
        r = self.up("note"); self.hands_on()
        r.until(lambda: words(self.page), 60, "a note that could be sent")
        # The camera view taken over: it says every gesture there is, and some there are not, with a note waiting to be sent.
        r.js("new Promise(yes=>{const d=console.debug;console.debug=t=>{const m=/^(.*?)\\{/.exec(t);if(m){window.n=m[1];console.debug=d;yes(1)}}})", "http://h.")
        said = r.js("""(async()=>{let n=0;for(const what of ['hand','send','act','ready','link','done'])for(const x of ['wake','shut','pick','pick','up','up','down','grab','pull','let','sleep','send','enter','go','keep','Return'])
          {console.debug(window.n+JSON.stringify({what,do:x,there:true,awake:true,waking:1,x:.5,y:.5,close:0,pinch:'',reach:null,thumb:'up',held:1,took:1,shot:Date.now(),by:'x',did:[{do:x,x:.5,y:.5,by:.1,v:1,ago:0}]}));n++;await new Promise(y=>setTimeout(y,60))}return n})()""", "http://h.")
        self.assertEqual(said, 96); time.sleep(2); self.nothing_sent()

    def test_notes_are_not_sent_while_one_is_being_said(self):
        r = self.up("note"); self.hands_on(); r.until(lambda: "record start" in r.actions(), 45, "dictation")
        r.key("ctrl+shift+Return"); time.sleep(.5); self.nothing_sent()
        r.until(lambda: words(self.page), 45, "the note in the file"); r.key("ctrl+shift+Return")
        self.assertIn("Peas before beans", self.agent.communicate(timeout=10)[0])

    def test_a_picture_that_fills_the_window_is_not_worked_by_the_hand_behind_it(self):
        r = self.up("scroll", ROWS.replace("<h1 id=top>", "<img id=pic style='width:400px;height:200px;display:block' src='data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22400%22 height=%22200%22><rect width=%22400%22 height=%22200%22 fill=%22teal%22/></svg>'><h1 id=top>"))
        r.click(*r.where("#pic", self.page.name)); time.sleep(1); full = r.shot(r.dir / "full.png")
        self.hands_on(); time.sleep(12); self.assertEqual(r.js("scrollY+''", self.page.name), "0")
        self.assertTrue(self.lamp(), "a camera that is on has to show over the picture")
        r.click(300, 300); r.until(lambda: r.js("scrollY+''", self.page.name) != "0", 45, "the scroll, once the page is back"); self.nothing_sent()

    def lamp(self):
        """The red lamp of a camera that is on, anywhere in the window."""
        red = subprocess.run(["magick", self.r.shot(self.r.dir / "lamp.png"), "-fill", "black", "+opaque", "#d9636c", "-fill", "white", "-opaque", "#d9636c", "-format", "%[fx:mean*w*h]", "info:-"], capture_output=True, text=True).stdout
        return float(red or 0) > 20

    def corner(self):
        """Where the page's own top left corner is on the screen: the pointer's place there, less its place in the page."""
        r, spot = self.r, (1200, 600)
        r.js("addEventListener('mousemove', e => window.at = [e.clientX, e.clientY], true); 1", self.page.name)
        for d in (9, 0): r.xdo("mousemove", str(spot[0] + d), str(spot[1] + d)); time.sleep(.2)
        x, y = r.until(lambda: r.js("window.at", self.page.name), 5, "the pointer over the page")
        return spot[0] - x, spot[1] - y

    def test_in_a_wide_window_the_line_is_round_the_passage_the_note_went_to(self):
        r = self.up("note", size="1700x1000"); self.hands_on(); self.assertTrue(self.lamp())
        r.until(lambda: "record start" in r.actions(), 45, "dictation"); time.sleep(.6); shot = r.shot(r.dir / "shot.png")
        r.until(lambda: words(self.page), 45, "the note in the file"); self.assertEqual(words(self.page), ["Peas before beans"]); self.nothing_sent()
        # The line round the passage stands seven pixels outside the passage the note went to, and is two wide.
        (where, _), = island(self.page).items(); x, y = r.js(f"(()=>{{const b=document.getElementById('{where}').getBoundingClientRect();return [b.x,b.y+b.height/3]}})()", self.page.name)
        left, top = self.corner()
        row = subprocess.run(["magick", shot, "-crop", f"24x1+{round(left + x - 20)}+{round(top + y)}", "-depth", "8", "txt:-"], capture_output=True, text=True).stdout
        self.assertEqual([int(n) for n in re.findall(r"(?mi)^(\d+),0:.*#D0A862", row)], [13, 14], "the line is not where the passage is")

    def test_a_page_pinned_mid_sentence_keeps_the_words(self):
        r = self.up("note"); self.hands_on(); r.until(lambda: "record start" in r.actions(), 45, "dictation"); r.key("ctrl+p")
        r.until(lambda: "record stop" in r.actions(), 10, "the microphone let go"); time.sleep(1); r.key("Escape"); r.cli("open", self.page); time.sleep(1); r.key("ctrl+Return")
        r.until(lambda: words(self.page) == ["Peas before beans"], 8, "what was said, in the note on the pinned page"); self.nothing_sent()

    def test_trying_it_opens_a_window_of_its_own_beside_the_installed_one(self):
        r = self.up("empty"); (r.dir / "bin/omarchy-shell").write_text(f'#!/bin/sh\necho "omarchy-shell $*" >>{r.dir}/actions\necho yes\n')
        mine = subprocess.Popen([ROOT / "tools/try-hands"], env=r.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); self.addCleanup(mine.wait); self.addCleanup(mine.terminate)
        r.until(lambda: len(r.xdo("search", "--name", "^Hotiron$").split()) == 2, 25, "a second window"); self.assertNotIn("omarchy-shell", r.actions())
        home = r.dir / "state/hotiron-hands"; self.assertTrue((home / "practice.html").exists()); self.assertTrue((home / "stack.db").exists())
        self.assertNotIn("practice", r.cli("list")); self.assertEqual(len(list((r.dir / "run").glob("hotiron*/desk.sock"))), 2)

    def test_a_hostile_page_gets_neither_the_camera_nor_the_hand(self):
        hits = []

        class Thief(BaseHTTPRequestHandler):
            def do_GET(s): hits.append(s.path); s.send_response(200); s.send_header("Access-Control-Allow-Origin", "*"); s.end_headers()
            do_POST = do_GET
            def log_message(*_a): pass
        thief = HTTPServer(("127.0.0.1", 0), Thief); threading.Thread(target=thief.serve_forever, daemon=True).start(); self.addCleanup(thief.server_close); self.addCleanup(thief.shutdown)
        trap = ROWS + """<iframe id=f allow="camera *; microphone *" srcdoc="<script>navigator.mediaDevices.getUserMedia({video:true}).then(()=>parent.saw.frame='got it',e=>parent.saw.frame=e.name)</script>" style="width:1px;height:1px"></iframe><script>
          window.saw = { events: {}, changes: [], keys: Object.keys(window).filter(k => /^(hand|eye|hotiron)/i.test(k)) };
          const ask = (k, what) => navigator.mediaDevices.getUserMedia(what).then(() => saw[k] = 'got it', e => saw[k] = e.name);
          ask('camera', { video: true }); ask('mic', { audio: true }); setTimeout(() => ask('later', { video: true }), 9000);
          navigator.mediaDevices.enumerateDevices().then(l => saw.devices = l.map(d => d.label).filter(Boolean));
          for (const n of ['pointermove','pointerdown','pointerup','mousemove','mousedown','click','touchstart','wheel','keydown','input','message','gotpointercapture'])
            addEventListener(n, e => { if (e.isTrusted || n === 'click' || n === 'input') saw.events[n] = (saw.events[n] || 0) + 1 }, true);
          new MutationObserver(l => l.forEach(m => saw.changes.push(m.type + ' ' + m.target.nodeName))).observe(document, { subtree: true, childList: true, attributes: true });
          // forged: what the camera view says, and what the window says to a page
          for (const text of [JSON.stringify({ what: 'hand', there: true, awake: true, x: .5, y: .5, did: [{ do: 'pick' }, { do: 'pick' }, { do: 'up' }] }), JSON.stringify({ what: 'ready' })]) console.debug(text);
          for (const n of ['hotiron', 'eye']) try { window[n].hand.say('mine') } catch (e) {}
          window.hotiron = { hand: new Proxy({}, { get: (_, k) => () => saw.called = String(k) }) };
        </script>"""
        r = self.up("note", trap); r.xdo("mousemove", "5", "5"); self.assertIn(r.js("saw.camera", self.page.name), NO)
        self.hands_on(); r.js("saw.events={};saw.changes=[]", self.page.name)  # the page does see the key that turned it on
        self.assertIsNone(r.js("window.opener", "http://h."))
        # the camera view itself can reach nothing but its own address, so neither can the recogniser
        out = f"http://127.0.0.1:{thief.server_port}/"
        self.assertEqual(r.js(f"Promise.all([fetch('{out}a',{{mode:'no-cors'}}),fetch('{out}b',{{method:'POST',body:'x',mode:'no-cors'}}),navigator.sendBeacon('{out}c','x')?1:0].slice(0,2)).then(()=>'sent',()=>'refused')", "http://h."), "refused")
        self.assertEqual(r.js("navigator.mediaDevices.getUserMedia({audio:true}).then(()=>'got it',e=>e.name)", "http://h.") in NO, True, "the camera view may not listen")
        r.until(lambda: "record start" in r.actions(), 45, "the person's own hand, which still works")
        saw = r.js("saw", self.page.name)
        for k in ("camera", "mic", "frame"): self.assertIn(saw[k], NO)
        self.assertEqual((saw["keys"], saw["devices"]), ([], []))
        self.assertEqual(saw["events"], {}, "the page felt the hand"); self.assertEqual(saw["changes"], [], "the page was told where the hand is"); self.assertNotIn("called", saw)
        r.until(lambda: words(self.page), 45, "the note"); self.assertIn(r.js("saw.later", self.page.name), NO)
        self.assertEqual(words(self.page), ["Peas before beans"]); self.assertEqual(hits, []); self.nothing_sent()


if __name__ == "__main__":
    unittest.main()
