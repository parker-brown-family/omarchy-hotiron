import sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import still  # nothing here reaches the desktop
from hotiron import desk
from hotiron.desk import Desk

# What the page engine wrote on 2026-12-18 when it fell back to Vulkan and could never make a drawing context:
# these four lines, again and again, with the page blank. Paths shortened; the words are the engine's.
NEVER = b"""GBM is not supported with the current configuration. Fallback to Vulkan rendering in Chromium.
[1:2:1218/093341.677355:ERROR:shared_context_state.cc:573] OOP raster support disabled: GrContext creation failed.
[1:2:1218/093341.677388:ERROR:gpu_channel_manager.cc:995] ContextResult::kFatalFailure: Failed to initialize Skia for SharedContextState
[1:2:1218/093341.678032:ERROR:shared_image_stub.cc:605] SharedImageStub: unable to create context
[1:2:1218/093341.678052:ERROR:gpu_channel.cc:753] GpuChannel: Failed to create SharedImageStub
"""
LOST = b"[1:2:1218/092000.000:ERROR:shared_context_state.cc(1313)] SharedContextState context lost via Skia OOM.\n"
# Said by a window that draws: never a sign.
FINE = b"""GBM is not supported with the current configuration. Fallback to Vulkan rendering in Chromium.
[1:2:1218/092718.571568:ERROR:gl_utils.cc] [.WebGL-0x557c7ee72f40]GL Driver Message (OpenGL, Performance, GL_CLOSE_PATH_NV, High): GPU stall due to ReadPixels
[1:2:1218/083702.798984:ERROR:command_buffer_proxy_impl.cc] ContextResult::kTransientFailure: Failed to send GpuControl.CreateCommandBuffer.
"""


class Card(unittest.TestCase):
    """The window is opened again off the graphics card when the card won't draw its page, whichever way it fails."""

    def desk(self, said):
        home = Path(tempfile.mkdtemp()); (home / "window.log").write_bytes(said)
        return SimpleNamespace(store=SimpleNamespace(home=home), log_at=0, losses=[]), home / "window.log"

    def test_a_context_never_made_is_seen(self):
        d, _ = self.desk(NEVER * 5)
        self.assertTrue(Desk.lost(d))

    def test_a_context_lost_is_seen_as_before(self):
        d, _ = self.desk(LOST * 10)
        self.assertTrue(Desk.lost(d))

    def test_one_failure_the_engine_can_mend_is_left_alone(self):
        d, _ = self.desk(NEVER + LOST)
        self.assertFalse(Desk.lost(d))

    def test_a_window_that_draws_says_nothing_that_counts(self):
        d, _ = self.desk(FINE * 50)
        self.assertFalse(Desk.lost(d)); self.assertEqual(d.losses, [])

    def test_failures_spread_out_are_mended_ones(self):
        d, log = self.desk(NEVER * 4)
        self.assertFalse(Desk.lost(d))
        d.losses = [t - 6 for t in d.losses]  # six seconds ago
        with open(log, "ab") as f:
            f.write(NEVER)
        self.assertFalse(Desk.lost(d))

    def test_the_log_is_emptied_before_it_fills_the_disk_and_reading_starts_again(self):
        d, log = self.desk(b"")
        most, desk.MOST_LOG = desk.MOST_LOG, 4096
        try:
            with open(log, "ab") as f:  # the window's own way of writing: appended
                f.write(FINE * 30); f.flush()
                Desk.lost(d)
                self.assertEqual((log.stat().st_size, d.log_at), (0, 0))
                f.write(NEVER * 5); f.flush()
            self.assertTrue(Desk.lost(d), "what the window writes after the cut is read")
            self.assertTrue(log.read_bytes().startswith(b"GBM"))
        finally:
            desk.MOST_LOG = most


if __name__ == "__main__":
    unittest.main()
