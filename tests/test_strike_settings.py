"""The strike's settings come from [strike] in config.toml. A value out of its range, of the wrong kind, or under an unknown key is
dropped and the default stands, so a slip in the file never makes the strike last a minute or never end."""
import os, re, sys, tempfile, threading, types, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron.desk import Desk, STRIKE, STRIKE_RANGES, strike_settings, ground, set_strike


class Settings(unittest.TestCase):
    def test_nothing_set_is_the_workshop_strike(self):
        self.assertEqual(strike_settings({}), STRIKE)
        self.assertEqual((STRIKE["strikes"], STRIKE["clunks"], STRIKE["pace"], STRIKE["on"], STRIKE["style"], STRIKE["hold"]), (2, 4, 1.54, True, "glitch", 2.25))

    def test_a_style_is_one_the_window_draws(self):
        self.assertEqual(strike_settings({"strike": {"style": "glow"}})["style"], "glow")
        for slip in ("burst", "GLITCH", 3, True, ["glitch"]):
            self.assertEqual(strike_settings({"strike": {"style": slip}})["style"], "glitch", slip)

    def test_every_shape_and_picture_the_strike_names_is_there(self):
        # Qt draws nothing at all for a shape it can't find, and the strike goes on without its anvil.
        window = Path(__file__).resolve().parents[1] / "window"
        named = set(re.findall(r'"(forge/[^"]+\.(?:mesh|hdr|png|frag|vert|qsb))"', (window / "Forge.qml").read_text()))
        self.assertEqual({Path(n).name for n in named if n.endswith(".mesh")}, {"anvil.mesh", "anvil-left.mesh", "anvil-right.mesh", "hammer.mesh"})
        self.assertEqual([n for n in sorted(named) if not (window / n).is_file()], [])

    def test_the_anvil_is_steel_unless_the_person_picks_plastic(self):
        self.assertEqual(STRIKE["look"], "steel"); self.assertEqual(strike_settings({"strike": {"look": "plastic"}})["look"], "plastic")
        self.assertEqual(strike_settings({"strike": {"look": "wood"}})["look"], "steel")

    def test_the_settings_card_changes_one_line_of_the_strike(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ["XDG_CONFIG_HOME"] = d; self.addCleanup(os.environ.pop, "XDG_CONFIG_HOME")
            f = Path(d) / "hotiron/config.toml"
            set_strike("style", "glow"); self.assertEqual(f.read_text(), '[strike]\nstyle = "glow"\n')
            f.write_text('screen = "here"\n# mine\n[strike]\npace = 1.2  # fast\non = true\n[later]\nx = 1\n')
            set_strike("pace", 1.6400000000000001); set_strike("hold", 3)
            self.assertEqual(f.read_text(), 'screen = "here"\n# mine\n[strike]\nhold = 3.0\npace = 1.64\non = true\n[later]\nx = 1\n')
            f.write_text("# mine\nscreen = \"here\""); set_strike("pace", 0.5)
            self.assertEqual(f.read_text(), '# mine\nscreen = "here"\n\n[strike]\npace = 0.5\n')
            for key, slip in (("style", 'glow"\non = false'), ("style", "burst"), ("pace", 9), ("pace", True), ("on", 1), ("colour", "red")):
                with self.assertRaises(ValueError, msg=(key, slip)): set_strike(key, slip)
            self.assertEqual(f.read_text(), '# mine\nscreen = "here"\n\n[strike]\npace = 0.5\n', "a slip leaves the file alone")
            f.write_text("[strike]\nnot = = toml\n")
            with self.assertRaises(ValueError): set_strike("hold", 1)
            self.assertEqual(f.read_text(), "[strike]\nnot = = toml\n")

    def test_the_settings_card_offers_every_setting_the_strike_reads(self):
        book = (Path(__file__).resolve().parents[1] / "window/Book.qml").read_text()
        rows = re.findall(r'kind: "(?:flag|style)", as: "(\w+)"', book)
        dials = re.findall(r'^    \["(\w+)", "[^"]+", "[^"]+", [\d.]+, "[^"]*"\]', book, re.M)
        self.assertEqual(sorted(rows + dials), sorted(STRIKE_RANGES), "every [strike] key has one row on the card")
        self.assertEqual(len(STRIKE_RANGES), 16)
        with tempfile.TemporaryDirectory() as d:
            os.environ["XDG_CONFIG_HOME"] = d; self.addCleanup(os.environ.pop, "XDG_CONFIG_HOME")
            f = Path(d) / "hotiron/config.toml"
            set_strike("tilt", 40); set_strike("words", False); set_strike("shake", 1)
            self.assertEqual(f.read_text(), "[strike]\nshake = 1.0\nwords = false\ntilt = 40\n")
            for key, slip in (("tilt", 76), ("clunks", 0), ("words", 0), ("tilt", 2.5)):
                with self.assertRaises(ValueError, msg=(key, slip)): set_strike(key, slip)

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
        # and the open window hears of another one in the same theme
        desk = Desk.__new__(Desk); desk.lock, desk.docs, desk.seen, told = threading.RLock(), {}, (), []
        desk.store = types.SimpleNamespace(version=lambda: 1); desk.bump = lambda: told.append(ground())
        desk.tick(); desk.tick()
        (d / "next.png").write_bytes(b"\x89PNG"); (cur / "background").unlink(); (cur / "background").symlink_to(d / "next.png")
        desk.tick(); desk.tick()
        self.assertEqual([Path(p).name for p in told], ["wall.jpg", "next.png"])


if __name__ == "__main__":
    unittest.main()
