"""The strike (window/Forge.qml) in the real window, on a display of its own: sending lays the window down and strikes it,
a delivery welds it back as the next page, a key skips to the end, and notes that did not go end on the red card."""
import subprocess, sys, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig import Rig
from test_window import CLAUDE, PLAIN, words


def differ(a, b):
    """How far apart two pictures of the screen are, 0 to 1."""
    r = subprocess.run(["magick", "compare", "-metric", "RMSE", str(a), str(b), "null:"], capture_output=True, text=True)
    return float(r.stderr.split("(")[1].split(")")[0])


class Strike(unittest.TestCase):
    def setUp(self):
        self.r = Rig("1280x800", strike=True); self.addCleanup(self.r.stop)

    def ready(self, agent=True):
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
        self.r.key("Tab"); time.sleep(.4); self.r.key("ctrl+Return"); time.sleep(.6); self.r.type("Peas first"); self.r.key("ctrl+Return")
        self.r.until(lambda: words(page) == ["Peas first"], 5, "the note in the file"); self.r.key("Escape"); time.sleep(.6)
        return page, nxt, listen

    def shown(self, page):
        return self.r.js("document.visibilityState", page.name) == "visible"

    def test_a_delivered_send_strikes_the_window_and_welds_it_back_as_the_next_page(self):
        page, nxt, agent = self.ready()
        before = self.r.shot(self.r.dir / "before.png")
        self.r.key("ctrl+shift+Return"); time.sleep(1.2)
        self.assertGreater(differ(before, self.r.shot(self.r.dir / "mid.png")), 0.08, "the window lay down under the anvil")
        out, _ = agent.communicate(timeout=10)
        self.assertEqual(out.count("Peas first"), 1, out)
        self.r.until(lambda: self.shown(nxt), 12, "the next page")
        time.sleep(1.5); after = self.r.shot(self.r.dir / "after.png"); time.sleep(.5)
        self.assertLess(differ(after, self.r.shot(self.r.dir / "still.png")), 0.01, "the strike is over and nothing moves")
        self.assertEqual(self.r.complaints(), [])

    def test_a_key_skips_the_strike(self):
        page, nxt, agent = self.ready()
        self.r.key("ctrl+shift+Return"); time.sleep(.9); self.r.key("space"); t = time.time()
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
        time.sleep(5)
        self.assertTrue(self.shown(page), "the same page stands back up")
        shot = self.r.shot(self.r.dir / "card.png")
        red = subprocess.run(["magick", str(shot), "-fuzz", "12%", "-fill", "white", "-opaque", "#d9636c", "-fill", "black", "+opaque", "white", "-format", "%[fx:mean*w*h]", "info:"], capture_output=True, text=True).stdout
        self.assertGreater(float(red), 800, "the card's red edge")
        self.assertEqual(self.r.complaints(), [])


if __name__ == "__main__":
    unittest.main()
