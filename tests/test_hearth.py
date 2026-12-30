"""The line round the open card and its page, drawn without a screen: it runs along edges and round corners, never across."""
import json, os, subprocess, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
QML = "/usr/lib/qt6/bin/qml"


def lines(cases):
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_FORCE_STDERR_LOGGING": "1"}  # else Qt writes to the journal
    env.pop("WAYLAND_DISPLAY", None); env.pop("DISPLAY", None)
    r = subprocess.run([QML, str(HERE / "hearth_probe.qml"), "--", json.dumps(cases)], env=env, capture_output=True, text=True, timeout=30)
    got = next((l.split("LINES ", 1)[1] for l in (r.stdout + r.stderr).splitlines() if "LINES " in l), None)
    assert got, r.stderr[-800:]
    return json.loads(got)


class Line(unittest.TestCase):
    def test_the_line_never_cuts_across(self):
        pane = [366, 12, 820, 840]
        cases = []
        # down the spine: the card at the top, a little below it, in the middle, near the foot, at the foot, and a little past it
        for y in (12, 13, 15, 20, 30, 36, 300, 700, 724, 735, 760):
            cases.append({"wide": True, "pane": pane, "card": [16, y, 350, 116]})
        # across the top: the card at the left, in the middle and at the right edge
        for x in (366, 600, 960, 970):
            cases.append({"wide": False, "pane": [12, 220, 1176, 668], "card": [x, 92, 226, 128]})
        for case, line in zip(cases, lines(cases)):
            self.assertTrue(line, case)
            for (x1, y1), (x2, y2) in zip(line, line[1:]):
                slant = abs(x2 - x1) > 1 and abs(y2 - y1) > 1
                self.assertFalse(slant and ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** .5 > 4, f"a slanted stretch from {(x1, y1)} to {(x2, y2)} in {case}")


if __name__ == "__main__":
    unittest.main()
