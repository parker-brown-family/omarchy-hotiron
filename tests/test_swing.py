"""How the strike's hammer comes down and what it does to the iron, worked out without a screen.

Parker, 2026-12-29: "the handle comes down and is actually roughly parallel with the top of the anvil for almost the entire
descent", and the iron "starts straight and then it gets bent down with the main full strike". Then, on the first try: the tongs are
"IN THE AIR with the cold piece of the steel", the hot end is resting on the anvil, waiting, and the bend is a third the size."""
import json, os, subprocess, unittest
from pathlib import Path
from test_strike_window import no_3d

HERE = Path(__file__).resolve().parent
TUNED = {"clunks": 4, "swing": 1.0, "gap": 2.0, "pace": 1.54, "tilt": 26}


def swings(*cases):
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"}  # else Qt writes to the journal
    env.pop("WAYLAND_DISPLAY", None); env.pop("DISPLAY", None)
    r = subprocess.run(["/usr/lib/qt6/bin/qml", str(HERE / "swing_probe.qml"), "--", json.dumps([{"kind": k, "strike": {**TUNED, **s}} for k, s in cases])], env=env, capture_output=True, text=True, timeout=30)
    got = next((l.split("SWING ", 1)[1] for l in (r.stdout + r.stderr).splitlines() if "SWING " in l), None)
    assert got, r.stderr[-800:]
    return json.loads(got)


@unittest.skipIf(no_3d(), f"{no_3d()} is not installed (qt6-quick3d), so there is no hammer")
class Swing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.two, cls.one, cls.five, cls.cold = swings(("good", {"strikes": 2}), ("good", {"strikes": 1}), ("good", {"strikes": 5}), ("dud", {"strikes": 2}))

    def at(self, case, t):
        return min(case["seen"], key=lambda s: abs(s["t"] - t))

    def test_the_handle_is_level_nearly_all_the_way_down(self):
        for case in (self.two, self.one, self.five):
            hit = case["strikes"][-1]; down = [s for s in case["seen"] if hit - case["fall"] <= s["t"] < hit]
            self.assertLess(max(abs(s["angle"]) for s in down), 13, "never far from level")
            top, foot = down[0]["hand"], down[-1]["hand"]
            level = next(s["hand"] for s in down if abs(s["angle"]) < 5)
            self.assertGreater((level - foot) / (top - foot), .85, "and level for the last 85 % of the way")
            self.assertLess(abs(down[-1]["angle"]), 1, "level as it lands")

    def test_the_hand_comes_down_with_it(self):
        down = [s["hand"] for s in self.two["seen"] if self.two["strikes"][-1] - self.two["fall"] <= s["t"] < self.two["strikes"][-1]]
        self.assertEqual(down, sorted(down, reverse=True)); self.assertGreater(down[0] - down[-1], .5, "it used to stay where it was")

    def test_it_is_a_blow_and_not_a_press(self):
        # Parker, 2026-12-29: "it looks like it is PRESSINg... it needs to look like it is PROPER HAMMERING", and "the hot
        # iron soaks up a LOT of the energy though, so it comes up relatively slowly".
        hit = self.two["strikes"][-1]; h = lambda t: self.at(self.two, t)["hand"]
        speed = (h(hit - .02) - h(hit)) / .02
        self.assertGreater(speed, 4, "fast as it lands: the press it replaced came in at 1.8")
        self.assertGreater(speed, 2 * (h(hit - self.two["fall"]) - h(hit)) / self.two["fall"], "still gathering speed")
        down = [q["over"] for q in self.two["seen"] if hit - self.two["fall"] <= q["t"] < hit]; steps = [a - b for a, b in zip(down, down[1:])]
        self.assertTrue(all(b > a - 1e-4 for a, b in zip(steps, steps[1:])), "one smooth drop: the head never waits for the hand")
        after = hit + self.two["touch"] + .01
        self.assertAlmostEqual(h(after), h(after + .05), 2, "it stops dead")
        tap = self.two["strikes"][0]
        self.assertLess(h(tap + .25) - h(tap), .15, "and comes up slowly")

    def test_every_way_of_swinging_lands_on_the_iron_and_bends_it(self):
        for name, case in zip(("rhythm", "whip", "meteor"), swings(*[("good", {"stroke": n}) for n in ("rhythm", "whip", "meteor")])):
            with self.subTest(name):
                self.assertGreater(min(s["over"] for s in case["seen"]), -.003, "never through it")
                for hit in case["strikes"]:
                    self.assertLess(abs(self.at(case, hit)["over"]), .04)
                self.assertAlmostEqual(case["seen"][-1]["bend"], case["bent"], 3)

    def test_the_iron_is_straight_until_the_last_blow_bends_its_hot_end_flat(self):
        tap, blow = self.two["strikes"]
        self.assertEqual(self.at(self.two, tap + .1)["bend"], 0, "a tap leaves it straight")
        self.assertEqual(self.at(self.two, blow - .2)["bend"], 0)
        self.assertAlmostEqual(self.at(self.two, blow + .1)["bend"], self.two["bent"], 3)
        self.assertTrue(0 <= self.two["up"] - self.two["bent"] < 5, "its end lies all but flat on the anvil, and never through it")
        bends = [s["bend"] for s in self.five["seen"]]
        self.assertEqual(bends, sorted(bends), "every full blow bends it further, and it never springs back")

    def test_the_hot_end_rests_on_the_anvil_and_the_tongs_hold_the_cold_end_in_the_air(self):
        for case in (self.two, self.five, self.cold):
            for s in case["seen"]:
                self.assertAlmostEqual(s["hot"], 0, 2, "on the anvil's face, before the blow and after it")
                self.assertGreater(s["cold"], .15)

    def test_cold_iron_does_not_bend(self):
        self.assertEqual(max(s["bend"] for s in self.cold["seen"]), 0)

    def test_the_hammer_never_goes_through_the_iron(self):
        for case in (self.two, self.one, self.five, self.cold):
            self.assertGreater(min(s["over"] for s in case["seen"]), -.003)
            for hit in case["strikes"]:
                self.assertLess(abs(self.at(case, hit)["over"]), .02, "and it lands on it")


if __name__ == "__main__":
    unittest.main()
