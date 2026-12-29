import os, signal, sys, tempfile, time, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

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


class Blank(unittest.TestCase):
    """The window says its page draws nothing, though it was woken and opened again."""

    def desk(self, soft):
        did = []
        d = SimpleNamespace(soft=soft, blank=False, late=None, lost=lambda: False, bump=lambda: did.append("told"), without_the_card=lambda: did.append("off the card"))
        d.stays_blank = lambda: Desk.stays_blank(d)
        return d, did

    def test_on_the_card_it_is_opened_again_without_it(self):
        d, did = self.desk(soft=False); Desk.act(d, {"do": "blank"})
        with mock.patch.object(desk.subprocess, "run") as ran: Desk.drawn(d)
        self.assertEqual(did, ["off the card"]); ran.assert_not_called()

    def test_off_the_card_already_the_person_is_told_once(self):
        d, did = self.desk(soft=True); Desk.act(d, {"do": "blank"})
        with mock.patch.object(desk.subprocess, "run") as ran: Desk.drawn(d); Desk.drawn(d)
        self.assertEqual(did, ["told"]); self.assertEqual(d.late["said"], desk.BLANK); self.assertEqual(ran.call_args[0][0][0], "notify-send"); self.assertEqual(ran.call_count, 1)


class Back(unittest.TestCase):
    """A window that ended by itself comes back, and one that can't stay up is let go."""

    def ended(self, code, **kv):
        again = []
        d = SimpleNamespace(child=SimpleNamespace(returncode=code), bare=False, soft=False, crashed=None, **kv)
        d.again = lambda said, soft=True: again.append((said, soft))
        return d, again

    def test_a_crash_is_opened_again_once_and_not_for_ever(self):
        # 2026-12-22: the window died in the font library, and nothing brought it back.
        d, again = self.ended(-signal.SIGSEGV)
        self.assertTrue(Desk.back(d)); self.assertEqual(again, [(desk.CRASHED, False)], "with the card, as it was")
        self.assertFalse(Desk.back(d), "a second one within the minute stays closed"); self.assertEqual(len(again), 1)
        d.crashed -= 61
        self.assertTrue(Desk.back(d), "one an hour later is another crash")

    def test_a_window_somebody_closed_stays_closed(self):
        for code in (0, 1, 4, -signal.SIGTERM, -signal.SIGKILL):
            d, again = self.ended(code)
            self.assertFalse(Desk.back(d), code); self.assertEqual(again, [])

    def test_nowhere_to_draw_is_tried_once_more_without_the_card(self):
        d, again = self.ended(3)
        self.assertTrue(Desk.back(d)); self.assertEqual(again, [(desk.BARE, True)]); self.assertFalse(Desk.back(d))


class Steady(unittest.TestCase):
    """Pages start without an NVIDIA card, which blinks them while it is busy, unless the person asked for it."""

    def test_who_starts_without_the_card(self):
        for card, said, without in (("nvidia", {}, True), ("nvidia", {"draw": "card"}, False), ("nvidia", {"draw": "?"}, True), ("mesa", {}, False)):
            with mock.patch.dict(os.environ, {"__GLX_VENDOR_LIBRARY_NAME": card}), mock.patch.object(desk, "config", return_value=said):
                self.assertEqual(desk.steady(), without, (card, said))


    def test_a_window_opened_from_a_link_is_not_told_and_looks_at_the_screens(self):
        for driver, status, yes in (("nvidia", "connected", True), ("nvidia", "disconnected", False), ("i915", "connected", False)):
            drm = Path(tempfile.mkdtemp()); (drm / "drivers" / driver).mkdir(parents=True)
            (drm / "card1-DP-2/device/device").mkdir(parents=True); (drm / "card1-DP-2/status").write_text(status + "\n")
            (drm / "card1-DP-2/device/device/driver").symlink_to(drm / "drivers" / driver)
            with mock.patch.dict(os.environ):
                os.environ.pop("__GLX_VENDOR_LIBRARY_NAME", None)
                self.assertEqual(desk.nvidia(drm), yes, (driver, status))
                os.environ["__GLX_VENDOR_LIBRARY_NAME"] = "mesa"
                self.assertFalse(desk.nvidia(drm), "the desktop's own word stands")


class Room(unittest.TestCase):
    """How much of the card is free, asked before the page engine starts on it."""

    def room(self, out, card="nvidia"):
        with mock.patch.dict(os.environ, {"__GLX_VENDOR_LIBRARY_NAME": card}), mock.patch.object(desk.shutil, "which", return_value="/usr/bin/nvidia-smi"), \
                mock.patch.object(desk.doors, "run", return_value=(0, out, "")) as ran:
            return desk.room(), ran.call_count

    def test_what_the_card_says(self):
        self.assertEqual(self.room("419")[0], 419); self.assertEqual(self.room("0\n")[0], 0); self.assertEqual(self.room("300\n9000\n")[0], 9000)

    def test_a_card_that_cant_say_is_not_a_full_one(self):
        for out in ("", None, "[N/A]", "No devices were found"):
            self.assertIsNone(self.room(out)[0], out)

    def test_a_card_the_desktop_isnt_drawn_with_is_never_woken_to_ask(self):
        self.assertEqual(self.room("419", card="mesa"), (None, 0))


if __name__ == "__main__":
    unittest.main()
