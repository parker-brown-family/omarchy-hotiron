"""The window's kept place: read from Hyprland's own listings, with Hyprland stood in for by a list of what it says."""
import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron import home

UPRIGHT = {"id": 0, "name": "DP-2", "x": 1600, "y": 0, "width": 1920, "height": 1080, "scale": 1, "transform": 3, "reserved": [0, 26, 0, 0]}
FLAT = {"id": 1, "name": "eDP-1", "x": 0, "y": 0, "width": 2560, "height": 1600, "scale": 1.6, "transform": 0, "reserved": [0, 26, 0, 0]}


def win(pid, at, size, ws=12, mon=0, floating=False):
    return {"pid": pid, "address": f"0x{pid:x}", "at": at, "size": size, "workspace": {"id": ws, "name": str(ws)}, "monitor": mon, "floating": floating, "mapped": True}


class Hypr:
    """Answers the listings from a script of states, one after each command, and keeps the commands."""
    def __init__(self, states):
        self.states, self.said = list(states), []

    def listing(self, what):
        return [UPRIGHT, FLAT] if what == "monitors" else self.states[0]

    def dispatch(self, lua):
        self.said.append(lua)
        if len(self.states) > 1:
            self.states.pop(0)
        return True


class Place(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.path = self.dir / "place.json"
        self.real = home.listing, home.dispatch

    def tearDown(self):
        home.listing, home.dispatch = self.real

    def use(self, hypr):
        home.listing, home.dispatch = hypr.listing, hypr.dispatch

    def test_the_upright_screen_is_measured_on_its_side(self):
        self.assertEqual(home.area(UPRIGHT), (1600, 26, 1080, 1894))
        self.assertEqual(home.area(FLAT), (0, 26, 1600, 974))

    def test_where_on_its_screen_the_window_stands(self):
        home.listing = lambda what: [UPRIGHT, FLAT] if what == "monitors" else [win(7, [1612, 38], [1056, 928]), win(8, [10, 40], [500, 400], mon=1)]
        self.assertEqual(home.under(7), {"x": 12, "y": 38, "width": 1080, "height": 1920})
        self.assertEqual(home.under(8), {"x": 10, "y": 40, "width": 1600, "height": 1000})
        self.assertIsNone(home.under(9), "a window Hyprland doesn't know")

    def test_the_side_a_window_stands_on(self):
        a = home.area(UPRIGHT)
        self.assertEqual(home.side_of(win(1, [1612, 38], [1056, 1228]), a), "top")
        self.assertEqual(home.side_of(win(1, [1612, 1280], [1056, 628]), a), "bottom")
        self.assertIsNone(home.side_of(win(1, [1612, 38], [1056, 1870]), a), "filling the screen is no side")

    def test_keeping_the_place_writes_its_screen_workspace_side_and_size(self):
        self.use(Hypr([[win(7, [1612, 38], [1056, 1228]), win(8, [1612, 1280], [1056, 628])]]))
        said, good = home.remember(7, self.path)
        self.assertTrue(good)
        self.assertEqual(json.loads(self.path.read_text()), {"monitor": "DP-2", "workspace": "12", "side": "top", "size": [1056, 1228]})
        self.assertIn("the top of the upright screen", said)

    def test_a_floating_window_is_not_kept(self):
        self.use(Hypr([[win(7, [100, 100], [800, 600], floating=True)]]))
        self.assertFalse(home.remember(7, self.path)[1])
        self.assertFalse(self.path.exists())

    def test_with_no_place_kept_nothing_is_moved(self):
        h = Hypr([[win(7, [10, 40], [800, 900], ws=1, mon=1)]]); self.use(h)
        self.assertFalse(home.go_home(7, self.path))
        self.assertEqual(h.said, [])

    def test_it_goes_back_to_its_workspace_and_its_side_at_its_size(self):
        self.path.write_text(json.dumps({"monitor": "DP-2", "workspace": "12", "side": "top", "size": [1056, 1228]}))
        elsewhere = [win(7, [10, 40], [790, 900], ws=1, mon=1), win(8, [1612, 38], [1056, 1870])]
        below = [win(7, [1612, 960], [1056, 948]), win(8, [1612, 38], [1056, 912])]
        side_by_side = [win(7, [2140, 38], [528, 1870]), win(8, [1612, 38], [528, 1870])]
        on_top = [win(7, [1612, 38], [1056, 912]), win(8, [1612, 960], [1056, 948])]
        h = Hypr([elsewhere, below, below, side_by_side, side_by_side, below, below, on_top, on_top, on_top]); self.use(h)
        self.assertTrue(home.go_home(7, self.path))
        self.assertIn('workspace = "12"', h.said[0])
        self.assertIn("focus", h.said[1])
        self.assertIn('"togglesplit"', "".join(h.said))
        self.assertIn('direction = "u"', "".join(h.said))
        self.assertIn("x = 1056, y = 1228, relative = false", h.said[-1])

    def test_a_floating_window_is_only_given_the_keyboard(self):
        self.path.write_text(json.dumps({"monitor": "DP-2", "workspace": "12", "side": "top", "size": [1056, 1228]}))
        h = Hypr([[win(7, [100, 100], [800, 600], ws=1, mon=1, floating=True)]]); self.use(h)
        self.assertTrue(home.go_home(7, self.path))
        self.assertEqual(len(h.said), 1)
        self.assertIn("focus", h.said[0])


if __name__ == "__main__":
    unittest.main()
