import sys, tempfile, threading, unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron.desk import Desk


class Hush(unittest.TestCase):
    """The microphone is ours until dictation says it stopped."""

    def desk(self, code):
        said = Path(tempfile.mkdtemp()) / "said.txt"; said.write_text("half a note")
        d = SimpleNamespace(lock=threading.Lock(), said=said, asked=[])
        d.voxtype = lambda *a, **k: d.asked.append(a) or SimpleNamespace(returncode=code)
        return d, said

    def test_a_stop_that_failed_is_said_and_the_recording_is_still_ours(self):
        d, said = self.desk(1)
        self.assertIn("still be listening", Desk.hush(d))
        self.assertEqual(d.said, said, "kept, so the next hush or the window closing tries again")
        self.assertTrue(said.exists())

    def test_a_stop_that_worked_forgets_it(self):
        d, said = self.desk(0)
        self.assertEqual(Desk.hush(d), "")
        self.assertIsNone(d.said); self.assertFalse(said.exists())
        self.assertEqual(d.asked, [("record", "cancel")])

    def test_nothing_started_here_is_never_stopped(self):
        d, _ = self.desk(0); d.said = None
        self.assertEqual(Desk.hush(d), ""); self.assertEqual(d.asked, [])


if __name__ == "__main__":
    unittest.main()
