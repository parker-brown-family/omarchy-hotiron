"""The strike (window/Forge.qml) in the real window, on a display of its own: sending lays the window down and strikes it,
a delivery welds it back as the next page, a key skips to the end, notes that did not go end on the red card, and an answer
that is slow to come gives the window back. The display is drawn in software: the first frame of the anvil took 0.6 s on an
idle machine and 3 s on a busy one, so these wait for what they look for, and never judge one picture at a fixed moment."""
import os, shutil, signal, subprocess, sys, tempfile, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from rig import ROOT, Rig
from test_window import CLAUDE, PLAIN, words


def differ(a, b):
    """How far apart two pictures of the screen are, 0 to 1."""
    r = subprocess.run(["magick", "compare", "-metric", "RMSE", str(a), str(b), "null:"], capture_output=True, text=True)
    return float(r.stderr.split("(")[1].split(")")[0])


def no_3d():
    """What the window lacks to draw the strike, or None. Forge.qml loads only where all of these are installed."""
    roots = [Path(p) for p in os.environ.get("QML_IMPORT_PATH", "").split(":") if p] + [Path("/usr/lib/qt6/qml"), Path("/usr/lib64/qt6/qml")]
    return next((m for m in ("QtQuick3D", "QtQuick3D/Helpers", "QtQuick3D/Particles3D") if not any((r / m / "qmldir").is_file() for r in roots)), None)


@unittest.skipIf(no_3d(), f"{no_3d()} is not installed (qt6-quick3d), so the window has no strike to look at, only its card")
class Strike(unittest.TestCase):
    def setUp(self):
        self.r = Rig("1280x800", strike=True); self.addCleanup(self.r.stop)

    def ready(self, agent=True, warm=False):
        """A page with a note ready to send, and the next page waiting behind it."""
        nxt = self.r.page("rafters.html", PLAIN.replace("Seeds", "Rafters")); self.r.cli("add", nxt)
        page = self.r.page("seeds.html", PLAIN)
        listen = self.r.listen("add", page, "--wait", **CLAUDE) if agent else None
        if listen:
            self.addCleanup(listen.kill)
        else:
            self.r.cli("add", page, **CLAUDE)
        time.sleep(1); self.r.start("open", page)
        self.r.until(lambda: self.r.js("document.readyState", page.name) == "complete", 20, "the page"); time.sleep(2.5)  # and the strike built behind it
        if warm: self.warm()
        self.r.key("Tab"); time.sleep(.4); self.r.key("ctrl+Return"); time.sleep(.6); self.r.type("Peas first"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["Peas first"], 5, "the note in the file"); self.r.key("Escape"); time.sleep(.6)
        return page, nxt, listen

    def warm(self):
        """Wait out the strike's warm-up. Drawn in software, the plastic's first frame held the window for 11 s, and keys pressed then are lost."""
        time.sleep(1)
        def answers():
            a = self.r.shot(self.r.dir / "a.png"); self.r.key("Tab"); time.sleep(.3)
            return differ(a, self.r.shot(self.r.dir / "b.png")) > 0
        self.r.until(answers, 40, "a window that answers a key")

    def test_every_font_is_added_before_there_is_a_page_engine(self):
        # 2026-12-22: the strike loaded its letters while a thread of the engine was going through the list of fonts, and
        # the window died. Whether the two meet is chance, so what is held to is that they can't.
        subprocess.run(["gcc", "-shared", "-fPIC", "-o", self.r.dir / "fonts.so", ROOT / "tests/fonts.c", "-ldl"], check=True)
        self.r.env["LD_PRELOAD"] = str(self.r.dir / "fonts.so")
        page = self.r.page("seeds.html", PLAIN); self.r.start("open", page)
        self.r.until(lambda: self.r.js("document.readyState", page.name) == "complete", 20, "the page"); time.sleep(3)  # and the strike built behind it
        self.assertEqual([l for l in self.r.log().splitlines() if l.startswith("FONT ADDED")], ["FONT ADDED before the engine"])

    def lies_down(self, before, seconds=25):
        """Wait until the screen is no longer the window as it was. Says why, when it never moves."""
        end, worst = time.time() + seconds, 0
        while time.time() < end:
            worst = max(worst, differ(before, self.r.shot(self.r.dir / "mid.png")))
            if worst > 0.08:
                return
            self.assertEqual(self.r.complaints(), [], "the strike could not be loaded or drawn")
        self.fail(f"the strike loaded without a complaint, and the window never lay down in {seconds} s (it moved by {worst:.3f}); the log ends: {self.r.log()[-600:]}")

    def stands(self, before, seconds):
        """Wait until the screen is the window as it was, whatever its belt and its button now say."""
        end, last = time.time() + seconds, 1
        while time.time() < end and last > 0.05:
            time.sleep(.3); last = differ(before, self.r.shot(self.r.dir / "up.png"))
        return last

    def shown(self, page):
        return self.r.js("document.visibilityState", page.name) == "visible"

    def test_a_delivered_send_strikes_the_window_and_welds_it_back_as_the_next_page(self):
        page, nxt, agent = self.ready()
        before = self.r.shot(self.r.dir / "before.png")
        self.r.key("ctrl+shift+Return"); self.lies_down(before)
        out, _ = agent.communicate(timeout=20)
        self.assertEqual(out.count("Peas first"), 1, out)
        self.r.until(lambda: self.shown(nxt), 25, "the next page")
        def still():
            after = self.r.shot(self.r.dir / "after.png"); time.sleep(.5)
            return differ(after, self.r.shot(self.r.dir / "still.png")) < 0.01
        self.r.until(still, 20, "the end of the strike, with nothing moving")
        self.assertEqual(self.r.complaints(), [])

    def breaks_into_the_desktop(self, look):
        # Parker, 2026-12-28: the plastic strike "reveal a blue black checkerboard instead of the desktop background UNDER the tile".
        # The window stands at 300,200 on a screen of 1920x1200, so that piece of the wallpaper is what the broken glass shows.
        self.r.stop()
        wall = Path(tempfile.mkdtemp()) / "a wall #1.png"; self.addCleanup(shutil.rmtree, wall.parent)
        subprocess.run(["magick", "-size", "2400x1200", "gradient:#702010-#105070", "-fill", "#c0a040", "-draw", " ".join(f"rectangle {x},{y} {x + 60},{y + 60}" for x in range(0, 2400, 150) for y in range((x // 150 % 2) * 70, 1200, 140)), wall], check=True)
        self.r = Rig("1280x800", ground=wall, strike=True); self.addCleanup(self.r.stop)
        (self.r.dir / "config/hotiron/config.toml").write_text(f'[strike]\nlook = "{look}"\npace = 0.5\ngone = 1.5\nflash = 0\nsparks = 0\nstrikes = 1\nclunks = 1\nwords = false\n')
        (self.r.dir / "bin/hyprctl").write_text("""#!/bin/sh
case "$1" in
clients) echo '[{"pid": '$(pgrep -P $PPID -f Main.qml)', "mapped": true, "at": [1900, 200], "size": [1280, 800], "monitor": 1, "workspace": {"id": 1, "name": "1"}}]' ;;
monitors) echo '[{"id": 1, "name": "A", "x": 1600, "y": 0, "width": 2400, "height": 3840, "scale": 2, "transform": 1, "reserved": [0, 26, 0, 0]}]' ;;
esac
""")
        self.r.env["HYPRLAND_INSTANCE_SIGNATURE"] = "rig"
        want = self.r.dir / "want.png"
        subprocess.run(["magick", wall, "-gravity", "center", "-crop", "1920x1200+0+0", "+repage", "-gravity", "northwest", "-crop", "1280x800+300+200", "+repage", want], check=True)
        self.ready(warm=True)
        self.r.key("ctrl+shift+Return")
        corners, best, end = ("300x130+0+0", "300x130+980+0"), 1, time.time() + 25
        piece = lambda f, c: subprocess.run(["magick", f, "-crop", c, "+repage", self.r.dir / f"{Path(f).stem}-{c}.png"], check=True) and self.r.dir / f"{Path(f).stem}-{c}.png"
        while time.time() < end and best > 0.04:
            shot = self.r.shot(self.r.dir / "void.png"); far = max(differ(piece(want, c), piece(shot, c)) for c in corners)
            if far < best:
                best = far; shutil.copy(shot, self.r.dir / "best.png")
        if os.environ.get("KEEP_SHOTS"):
            shutil.copy(self.r.dir / "best.png", Path(os.environ["KEEP_SHOTS"]) / f"{look}.png"); shutil.copy(want, Path(os.environ["KEEP_SHOTS"]) / "want.png")
        self.assertEqual(self.r.complaints(), [])
        self.assertLess(best, 0.04, "the desktop behind the window, where it is on the screen")

    def test_plastic_breaks_into_the_desktop_under_the_window(self):
        self.breaks_into_the_desktop("plastic")

    def test_steel_breaks_into_the_desktop_under_the_window(self):
        self.breaks_into_the_desktop("steel")

    def test_a_key_skips_the_strike(self):
        page, nxt, agent = self.ready()
        before = self.r.shot(self.r.dir / "before.png")
        self.r.key("ctrl+shift+Return"); self.lies_down(before); self.r.key("space"); t = time.time()
        self.r.until(lambda: self.shown(nxt), 6, "the next page")
        self.assertLess(time.time() - t, 2.5, "skipped, not played out")
        self.assertEqual(self.r.complaints(), [])

    def test_a_send_with_nothing_new_never_drops_the_anvil(self):
        # Parker, 2026-12-18: "it loads the anvil and everything, but then no hammer and payoff". The strike started on the
        # key before the desk had said whether anything could go; "Nothing new to send" then gave it no blows.
        page = self.r.page("seeds.html", PLAIN)
        listen = self.r.listen("add", page, "--wait", **CLAUDE); self.addCleanup(listen.kill)
        time.sleep(1); self.r.start("open", page)
        self.r.until(lambda: self.r.js("document.readyState", page.name) == "complete", 20, "the page"); time.sleep(2.5)
        self.r.key("Tab"); time.sleep(.4)
        before = self.r.shot(self.r.dir / "before.png")
        self.r.key("ctrl+shift+Return")
        worst = max(differ(before, self.r.shot(self.r.dir / f"after{i}.png")) for i in range(16))
        self.assertLess(worst, 0.05, "the window stayed as it was")
        self.assertEqual(self.r.complaints(), [])

    def test_notes_that_did_not_go_end_on_the_red_card_on_the_same_page(self):
        page, nxt, _ = self.ready(agent=False)
        self.r.key("ctrl+shift+Return")
        self.r.until(lambda: "wl-copy" in self.r.actions(), 6, "the notes on the clipboard")
        def red():
            shot = self.r.shot(self.r.dir / "card.png")
            return float(subprocess.run(["magick", str(shot), "-fuzz", "12%", "-fill", "white", "-opaque", "#d9636c", "-fill", "black", "+opaque", "white", "-format", "%[fx:mean*w*h]", "info:"], capture_output=True, text=True).stdout)
        time.sleep(3); self.r.until(lambda: red() > 800, 20, "the card's red edge")
        self.assertTrue(self.shown(page), "the same page stands back up")
        self.assertEqual(self.r.complaints(), [])

    def test_notes_that_wake_an_agent_are_struck_and_the_card_says_where_they_went(self):
        # Parker, 2026-12-29: "the hammer just floats". The wallpaper is one loud colour, so the screen fills with it only once the glass has broken.
        self.r.stop(); d = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, d); wall = d / "wall.png"
        subprocess.run(["magick", "-size", "1280x800", "xc:#ff00ff", wall], check=True)
        self.r = Rig("1280x800", ground=wall, strike=True); self.addCleanup(self.r.stop)
        (self.r.dir / "config/hotiron/config.toml").write_text('new_agent = "straight"\n[strike]\npace = 0.5\ngone = 1.5\nflash = 0\nsparks = 0\nclunks = 1\nwords = false\n')
        td = self.r.dir / "bin/terminal-delight"; log = self.r.dir / "td.log"
        td.write_text(f'#!/bin/sh\necho "$@" >>{log}\n[ "$2" = ping ] && exit 0\necho "4242 opening"\n'); td.chmod(0o755)
        self.r.env["HOTIRON_AGENT_OPENS"] = "claude"
        page, nxt, _ = self.ready(agent=False, warm=True)
        self.r.key("ctrl+shift+Return")
        def broken():
            shot = self.r.shot(self.r.dir / "void.png")
            return float(subprocess.run(["magick", shot, "-fuzz", "20%", "-fill", "black", "+opaque", "#ff00ff", "-fill", "white", "-opaque", "#ff00ff", "-format", "%[fx:mean]", "info:"], capture_output=True, text=True).stdout)
        most, end = 0, time.time() + 30
        while time.time() < end and most < .9: most = max(most, broken())
        self.assertGreater(most, .9, "the glass breaks: under a hammer that only waits, half the screen at most is wallpaper"); self.assertIn("request-tab", log.read_text())
        self.r.until(lambda: broken() < .02, 25, "the window whole again"); time.sleep(2)
        if os.environ.get("KEEP_SHOTS"): self.r.shot(Path(os.environ["KEEP_SHOTS"]) / "woken.png")
        self.assertTrue(self.shown(page), "the same page, under the card that says where they went")
        self.assertEqual(self.r.complaints(), [])

    def held(self):
        """A send under the anvil whose answer does not come: the desk behind the window stands still. Returns the way to let it go on."""
        got = self.ready(); before = self.r.shot(self.r.dir / "before.png")
        desk = self.r.app.pid; os.kill(desk, signal.SIGSTOP); self.addCleanup(os.kill, desk, signal.SIGCONT)
        self.r.key("ctrl+shift+Return"); self.lies_down(before)
        return got, before, lambda: os.kill(desk, signal.SIGCONT)

    def test_an_answer_that_is_slow_to_come_gives_the_window_back_and_strikes_when_it_does(self):
        # 2026-12-21: the anvil hung over the page while the send behind it waited, and nothing ever took it away.
        (page, nxt, agent), before, go_on = self.held()
        self.assertLess(self.stands(before, 25), 0.05, "the window stands back up, though no answer has come")
        self.assertIsNone(agent.poll(), "and nothing has been handed over yet")
        go_on(); self.lies_down(before)
        out, _ = agent.communicate(timeout=20)
        self.assertEqual(out.count("Peas first"), 1, out)
        self.r.until(lambda: self.shown(nxt), 25, "the next page")
        self.assertEqual(self.r.complaints(), [])

    def test_sending_again_while_the_first_is_on_its_way_says_so_and_sends_nothing_twice(self):
        (page, nxt, agent), before, go_on = self.held()
        self.assertLess(self.stands(before, 25), 0.05, "the window stands back up")
        foot = lambda shot: subprocess.run(["magick", shot, "-crop", "900x40+0+760", "-format", "%#", "info:"], capture_output=True, text=True).stdout
        now = lambda: foot(self.r.shot(self.r.dir / "foot.png"))
        quiet, since = now(), time.time()
        while time.time() - since < 13:  # what the window said of the wait goes after 12 seconds, and must not pass for an answer to the key
            if (is_ := now()) != quiet: quiet, since = is_, time.time()
            self.assertLess(time.time() - before.stat().st_mtime, 70, "the foot never came to rest"); time.sleep(.3)
        self.r.key("ctrl+shift+Return"); self.r.until(lambda: now() != quiet, 3, "word that the first is still on its way")
        go_on(); out, _ = agent.communicate(timeout=20); self.assertEqual(out.count("Peas first"), 1, out)
        self.assertEqual(self.r.complaints(), [])

    def test_a_strike_switched_off_in_the_settings_drops_no_anvil(self):
        home = self.r.dir / "state/hotiron"; home.mkdir(parents=True); (home / "window.ini").write_text("[General]\nstrike=0\n")
        page, nxt, agent = self.ready(); before = self.r.shot(self.r.dir / "before.png")
        self.r.key("ctrl+shift+Return"); sent, worst = time.time(), 0
        while not self.shown(nxt) and time.time() - sent < 10:
            worst = max(worst, differ(before, self.r.shot(self.r.dir / "after.png")))
        self.assertTrue(self.shown(nxt), "the next page opens at once"); self.assertLess(time.time() - sent, 4)
        self.assertLess(worst, 0.12, "nothing came down on the window"); self.assertIn("Peas first", agent.communicate(timeout=5)[0])
        self.assertEqual(self.r.complaints(), [])

    def test_a_late_answer_leaves_a_note_being_written_alone(self):
        (page, nxt, agent), before, go_on = self.held()
        self.assertLess(self.stands(before, 25), 0.05, "the window stands back up")
        self.r.click(640, 700); self.r.key("Tab"); time.sleep(.4); self.r.key("ctrl+Return"); time.sleep(.6); self.r.type("Then the beans")
        writing = self.r.shot(self.r.dir / "writing.png")
        go_on(); out, _ = agent.communicate(timeout=20)
        self.assertEqual((out.count("Peas first"), out.count("Then the beans")), (1, 0), out)
        time.sleep(2)
        self.assertLess(differ(writing, self.r.shot(self.r.dir / "still.png")), 0.08, "no anvil comes down on the note")
        self.assertTrue(self.shown(page), "and the page stays")
        self.r.key("ctrl+Return"); self.r.until(lambda: sorted(words(page)) == ["Peas first", "Then the beans"], 8, "the second note in the file")
        self.assertEqual(self.r.complaints(), [])

    def test_a_page_that_dies_under_the_anvil_takes_the_anvil_with_it(self):
        # Nothing will ever answer for a page whose process has ended, so nothing would ever take the anvil away.
        _, before, _ = self.held()
        for p in [p for p in self.r.ours() if b"--type=renderer" in Path(f"/proc/{p}/cmdline").read_bytes()]:
            os.kill(p, signal.SIGKILL)
        def quiet():  # under the anvil the iron breathes, so two pictures are never the same
            a = self.r.shot(self.r.dir / "gone.png"); time.sleep(.5)
            return differ(a, self.r.shot(self.r.dir / "gone2.png")) < 0.0005
        self.r.until(quiet, 15, "the window, still, with no anvil over it")
        self.assertEqual(self.r.complaints(), [])


if __name__ == "__main__":
    unittest.main()
