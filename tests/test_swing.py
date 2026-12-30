"""How the strike's hammer comes down and what it does to the iron, worked out without a screen.

Parker, 2026-12-29: it "needs to look like it is PROPER HAMMERING", "the hot iron soaks up a LOT of the energy though, so it comes
up relatively slowly", and of four swings he picked the whip, with "the maximum SNAP of the wrist in the arc swing". The iron "starts straight and then it gets bent down with the main full strike"; the tongs are "IN THE AIR with the cold
piece of the steel", and the hot end is resting on the anvil, waiting."""
import json, os, subprocess, unittest
from pathlib import Path
import still  # nothing here reaches the desktop
from test_strike_window import no_3d

HERE = Path(__file__).resolve().parent
TUNED = {"clunks": 4, "swing": 1.0, "gap": 2.0, "pace": 1.54, "tilt": 26}


def swings(*cases):
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"}  # else Qt writes to the journal
    env.pop("WAYLAND_DISPLAY", None); env.pop("DISPLAY", None)
    r = subprocess.run(["/usr/lib/qt6/bin/qml", str(HERE / "swing_probe.qml"), "--", json.dumps([{"news" if isinstance(k, dict) else "kind": k, "strike": {**TUNED, **s}} for k, s in cases])], env=env, capture_output=True, text=True, timeout=30)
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

    def fall(self, case):
        hit = case["strikes"][-1]; return [s for s in case["seen"] if hit - case["fall"] <= s["t"] < hit]

    def test_the_head_goes_round_the_wrist_in_an_arc(self):
        # Parker, 2026-12-29: "the head of the hammer swings on an arc around the wrist is what we are missing". It used to come
        # straight down over the iron, with the hand moved aside to keep it there.
        for case in (self.two, self.one, self.five):
            down = self.fall(case); top = max(down, key=lambda s: s["angle"])
            self.assertGreater(top["angle"], 55, "cocked well back"); self.assertGreater(top["out"], .4, "and out to the side, not over the iron")
            self.assertLess(abs(self.at(case, case["strikes"][-1])["angle"]), 1, "level as it lands"); self.assertLess(abs(down[-1]["out"]), .06)
            self.assertGreater(down[0]["over"] - down[-1]["over"], 3 * (down[0]["hand"] - down[-1]["hand"]), "the wrist brings it down, more than the arm")

    def test_the_wrist_is_loose_and_snaps_last(self):
        for case in (self.two, self.one, self.five):
            hit = case["strikes"][-1]; down = self.fall(case); start = hit - case["fall"]
            self.assertGreater(max(down, key=lambda s: s["angle"])["t"], start + .02, "the head is still going back as the hand starts down")
            turn = [a["angle"] - b["angle"] for a, b in zip(down, down[1:])]
            self.assertGreater(sum(turn[-4:]), .98 * max(sum(turn[k:k + 4]) for k in range(len(turn) - 3)), "and turns fastest as it lands")
        tap = self.two["strikes"][0]; lift = [s for s in self.two["seen"] if tap + .15 < s["t"] < tap + .45]
        self.assertLess(min(s["angle"] for s in lift), -1, "going up, the hand leads and the head hangs behind")

    def test_the_hand_comes_down_with_it(self):
        down = [s["hand"] for s in self.fall(self.two)]
        self.assertEqual(down, sorted(down, reverse=True)); self.assertGreater(down[0] - down[-1], .15)

    def test_it_is_a_blow_and_not_a_press(self):
        hit = self.two["strikes"][-1]; down = [s["over"] for s in self.fall(self.two)]; steps = [a - b for a, b in zip(down, down[1:])]
        speed = down[-6] / (hit - self.fall(self.two)[-6]["t"])
        self.assertGreater(speed, 6, "fast as it lands: the press it replaced came in at 1.8")
        self.assertGreater(speed, 2 * down[0] / self.two["fall"], "still gathering speed")
        self.assertTrue(all(b > a - 1e-4 for a, b in zip(steps, steps[1:])), "one smooth drop")
        h = lambda t: self.at(self.two, t)["hand"]; after = hit + self.two["touch"] + .01
        self.assertAlmostEqual(h(after), h(after + .05), 2, "it stops dead")
        tap = self.two["strikes"][0]
        self.assertLess(h(tap + .25) - h(tap), .15, "and comes up slowly")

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
        ends = swings(("good", {"strikes": 5, "swing": .06, "gap": .2}), ("good", {"strikes": 2, "swing": 2, "gap": 3.5}))   # as far as the settings go
        for case in (self.two, self.one, self.five, self.cold, *ends):
            self.assertGreater(min(s["over"] for s in case["seen"]), -.003)
            for hit in case["strikes"]:
                self.assertLess(abs(next(s["over"] for s in case["seen"] if s["t"] >= hit)), .005, "and it lands on it")

    def test_notes_on_their_way_are_struck_too_and_never_said_to_have_arrived(self):
        # Parker, 2026-12-29: "When I send - the hammer just floats and we don't have time to see it strike". His notes went to
        # agents that had to be woken, and an answer of "waiting" got no blow at all.
        n = {"n": 2, "who": "a new agent", "good": True}
        given, woken, busy, asks, unknown, failed = swings(*(({**n, **x}, {}) for x in (
            {"state": "delivered", "who": "Claude"}, {"state": "waiting", "how": "copy"}, {"state": "waiting", "who": "Claude"},
            {"state": "waiting", "how": "copy", "asks": True}, {"state": "unknown", "good": False}, {"state": "copied", "good": False})))
        for case in (given, woken, busy):
            self.assertEqual((case["blows"], case["breaks"]), (2, True), case)
        self.assertEqual([c["moves"] for c in (given, woken, busy)], [True, False, False], "only notes an agent has open the next page")
        self.assertEqual([c["says"] for c in (given, woken, busy)], ["2 notes handed to Claude", "2 notes on the way to a new agent", "2 notes queued for Claude"])
        self.assertEqual([c["blows"] for c in (asks, unknown)], [0, 0], "nobody can say yet")
        self.assertEqual((failed["blows"], failed["breaks"]), (1, False))


if __name__ == "__main__":
    unittest.main()
