"""Every key a Shortcut in the window answers is on the keys card (F1) and in the settings book, which both read keys.js."""
import re, unittest
from pathlib import Path

WINDOW = Path(__file__).resolve().parents[1] / "window"
SAID = {"Return": "Enter", "Escape": "Esc", "PgDown": "PgDn", "Left": "←", "Right": "→", "=": "+", "-": "–"}


def said(sequence):
    """How keys.js writes a Qt key sequence: "Ctrl+Shift+Return" is the keys Ctrl, Shift, Enter."""
    parts = re.findall(r"[^+]+|\+(?=\+|$)", sequence)
    return {SAID.get(p, p) for p in parts}


class Keys(unittest.TestCase):
    def test_every_shortcut_is_listed(self):
        rows = re.findall(r'\["([^"]*)", "[^"]*"\]', (WINDOW / "keys.js").read_text())
        listed = [set(r.replace(",", " , ").split()) | ({","} if "," in r else set()) for r in rows if r]
        missing = []
        for qml in WINDOW.glob("*.qml"):
            for group in re.findall(r"sequences: \[([^\]]*)\]", qml.read_text()):
                keys = re.findall(r'"([^"]+)"', group)
                for k in keys:
                    if not any(said(k) <= row for row in listed):
                        missing.append(f"{qml.name}: {k}")
        self.assertEqual(missing, [], "a key that works is listed in window/keys.js")

    def test_the_reading_of_a_sequence(self):
        self.assertEqual(said("Ctrl+Shift+Return"), {"Ctrl", "Shift", "Enter"})
        self.assertEqual(said("Ctrl++"), {"Ctrl", "+"})
        self.assertEqual(said("Alt+-"), {"Alt", "–"})


if __name__ == "__main__":
    unittest.main()
