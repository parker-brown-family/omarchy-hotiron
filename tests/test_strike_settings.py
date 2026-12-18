"""The strike's settings come from [strike] in config.toml. A value out of its range, of the wrong kind, or under an unknown key is
dropped and the default stands, so a slip in the file never makes the strike last a minute or never end."""
import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from hotiron.desk import STRIKE, strike_settings, ground


class Settings(unittest.TestCase):
    def test_nothing_set_is_the_workshop_strike(self):
        self.assertEqual(strike_settings({}), STRIKE)
        self.assertEqual((STRIKE["strikes"], STRIKE["clunks"], STRIKE["pace"], STRIKE["on"], STRIKE["style"], STRIKE["hold"]), (2, 4, 1.54, True, "glitch", 2.25))

    def test_a_style_is_one_the_window_draws(self):
        self.assertEqual(strike_settings({"strike": {"style": "glow"}})["style"], "glow")
        for slip in ("burst", "GLITCH", 3, True, ["glitch"]):
            self.assertEqual(strike_settings({"strike": {"style": slip}})["style"], "glitch", slip)

    def test_values_in_range_are_kept(self):
        got = strike_settings({"strike": {"strikes": 5, "swing": 0.3, "on": False, "tilt": 0}})
        self.assertEqual((got["strikes"], got["swing"], got["on"], got["tilt"]), (5, 0.3, False, 0))

    def test_a_slip_leaves_the_default(self):
        got = strike_settings({"strike": {"strikes": 40, "pace": -1, "gap": "long", "on": "no", "clunks": 2.5, "colour": "red", "words": 1}})
        for k in ("strikes", "pace", "gap", "on", "clunks", "words"):
            self.assertEqual(got[k], STRIKE[k], k)
        self.assertNotIn("colour", got)

    def test_not_a_table_is_the_default(self):
        self.assertEqual(strike_settings({"strike": "off"}), STRIKE)


class Ground(unittest.TestCase):
    def test_the_wallpaper_only_when_it_is_a_picture(self):
        d = Path(tempfile.mkdtemp()); cur = d / "omarchy/current"; cur.mkdir(parents=True)
        old = os.environ.get("XDG_STATE_HOME"); os.environ["XDG_STATE_HOME"] = str(d)
        self.addCleanup(lambda: os.environ.__setitem__("XDG_STATE_HOME", old) if old else os.environ.pop("XDG_STATE_HOME"))
        self.assertIsNone(ground())
        (d / "notes.txt").write_text("x"); (cur / "background").symlink_to(d / "notes.txt")
        self.assertIsNone(ground(), "a file that is not a picture")
        (cur / "background").unlink(); (d / "wall.jpg").write_bytes(b"\xff\xd8\xff"); (cur / "background").symlink_to(d / "wall.jpg")
        self.assertEqual(ground(), str((d / "wall.jpg").resolve()))


if __name__ == "__main__":
    unittest.main()
