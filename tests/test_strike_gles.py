"""The strike's warm-up on OpenGL ES, which the other tests never reach: they draw with Mesa's desktop OpenGL on Xvfb.
On NVIDIA under Wayland the window gets OpenGL ES 3.2, where a glow buffer 0 pixels high killed the window 1.5 s after
it opened (the warm-up drew at 64 by 40). Here the real window opens, strike on, under a private headless sway on the
graphics card, and has to outlive the warm-up. Skipped where there is no sway or no card to draw with."""
import os, shutil, subprocess, time, unittest
from pathlib import Path
import still  # nothing here reaches the desktop
from rig import Rig, ROOT


@unittest.skipUnless(shutil.which("sway") and list(Path("/dev/dri").glob("renderD*")), "needs sway and a graphics card")
class StrikeOnGLES(unittest.TestCase):
    def test_the_window_outlives_the_warm_up(self):
        r = Rig("1280x800", strike=True); self.addCleanup(r.stop)
        run = Path(r.env["XDG_RUNTIME_DIR"]); conf = r.dir / "sway.conf"
        conf.write_text("output HEADLESS-1 resolution 1280x800\n")
        sway = subprocess.Popen(["sway", "-c", conf], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env={"HOME": os.environ["HOME"], "PATH": os.environ["PATH"], "XDG_RUNTIME_DIR": str(run),
                                     "WLR_BACKENDS": "headless", "WLR_LIBINPUT_NO_DEVICES": "1"})
        self.addCleanup(sway.wait); self.addCleanup(sway.terminate)
        r.until(lambda: [p for p in run.glob("wayland-*") if not p.name.endswith(".lock")], 10, "sway")
        env = {k: v for k, v in r.env.items() if k not in ("DISPLAY", "__GLX_VENDOR_LIBRARY_NAME")}
        env.update(QT_QPA_PLATFORM="wayland", WAYLAND_DISPLAY=next(p.name for p in run.glob("wayland-*") if not p.name.endswith(".lock")))
        page = r.page("seeds.html", "<!doctype html><title>Seeds</title><h1>Seeds</h1><p>An invented page.</p>")
        subprocess.run([ROOT / "bin/hotiron", "add", page], env=env, capture_output=True, timeout=60, check=True)
        app = subprocess.Popen([ROOT / "bin/hotiron", "open", page], env=env, stdout=open(r.dir / "out", "w"), stderr=subprocess.STDOUT)
        self.addCleanup(app.terminate)

        def window():  # the window's own qml, told apart from any other by this rig's folder
            return subprocess.run(["pgrep", "-f", f"[q]ml .*{ROOT}/window/Main.qml.*{r.dir}"], capture_output=True, text=True).stdout.split()
        r.until(window, 20, "the window")
        self.addCleanup(lambda: [subprocess.run(["kill", p]) for p in window()])
        time.sleep(8)  # the warm-up fires 1.5 s after the window hands itself over
        log = Path(env["XDG_STATE_HOME"]) / "hotiron/window.log"
        self.assertTrue(window(), "the window died after opening:\n" + (log.read_text() if log.exists() else ""))
        self.assertNotIn("1D textures are not supported", log.read_text() if log.exists() else "")


if __name__ == "__main__":
    unittest.main()
