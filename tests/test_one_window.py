"""One window, however a page is opened: the way Terminal Delight opens one on Ctrl+Click, with the Omarchy shell
running, on a display of its own. Terminal Delight runs `uwsm-app -- xdg-open PAGE`, which comes here as
`hotiron open PAGE` through hotiron.desktop."""
import os, shutil, signal, subprocess, sys, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rig import ROOT, Rig

PAGE = "<!doctype html><title>{0}</title><style>body{{margin:60px;font:20px sans-serif}}</style><h1>{0}</h1><p>Beans go in first.</p>"


@unittest.skipUnless(shutil.which("quickshell"), "no quickshell here")
class OneWindow(unittest.TestCase):
    def setUp(self):
        self.r = Rig(); self.addCleanup(self.r.stop)
        self.r.env["HYPRLAND_INSTANCE_SIGNATURE"] = "rig"  # so the window is brought forward, through the stand-in hyprctl
        conf = self.r.dir / "shell"; conf.mkdir()
        (conf / "shell.qml").write_text(f'import QtQuick\nimport Quickshell\nShellRoot {{ Loader {{ source: "file://{ROOT}/Service.qml" }} }}\n')
        self.qs = subprocess.Popen(["quickshell", "-p", str(conf)], env=self.r.env, stdout=open(self.r.dir / "qs", "w"), stderr=subprocess.STDOUT)
        self.addCleanup(self.qs.wait); self.addCleanup(self.qs.terminate)
        call = lambda *a: subprocess.run(["quickshell", "ipc", "-p", str(conf), "call", "hotiron", *a], env=self.r.env, capture_output=True, text=True).stdout.strip()
        self.r.until(lambda: call("started", "1") == "no", 12, "the shell")
        (self.r.dir / "bin/omarchy-shell").write_text(f'#!/bin/sh\nexec quickshell ipc -p {conf} call "$@"\n')

    def click(self, page):
        """What a Ctrl+Click in Terminal Delight comes to."""
        p = subprocess.Popen([ROOT / "bin/hotiron", "open", page], env=self.r.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(p.stdout.close); self.addCleanup(lambda: p.poll() is None and p.kill())
        return p

    def windows(self):
        return self.r.xdo("search", "--name", "^Hotiron$").split()

    def showing(self, page):
        return self.r.js("document.readyState", page.name) == "complete"

    def test_a_click_opens_the_page_in_the_one_window_and_brings_it_forward(self):
        a, b, c = (self.r.page(f"{n}.html", PAGE.format(n)) for n in ("Beans", "Peas", "Kale"))

        # Two clicks at once with no window: one window, and both clicks are done.
        first, second = self.click(a), self.click(b)
        self.r.until(lambda: first.poll() is not None and second.poll() is not None, 30, "both clicks done")
        self.assertEqual((first.returncode, second.returncode), (0, 0), first.stdout.read() + second.stdout.read())
        self.r.until(self.windows, 20, "the window"); time.sleep(2)
        self.assertEqual(len(self.windows()), 1, "two clicks at once started two windows")

        # A click while the window is up: the same window shows it, and is brought forward.
        program = int(subprocess.run(["pgrep", "-f", "-P", str(self.qs.pid), "hotiron window"], capture_output=True, text=True).stdout.split()[0])
        window = int(subprocess.run(["pgrep", "-P", str(program)], capture_output=True, text=True).stdout.split()[0])
        before = self.r.actions().count(f"pid:{window}")
        self.assertEqual(self.click(b).wait(20), 0)
        self.r.until(lambda: self.showing(b), 20, "the second page")
        self.assertEqual(len(self.windows()), 1)
        self.r.until(lambda: self.r.actions().count(f"pid:{window}") > before, 5, "the window brought forward")

        # A click while the window is too busy to answer, for longer than the opener used to wait before starting
        # another: it waits for that window and never starts a second.
        os.kill(program, signal.SIGSTOP); self.addCleanup(lambda: os.kill(program, signal.SIGCONT))
        late = self.click(c)
        for _ in range(40):  # the opener used to give up after about twenty seconds, more on a busy machine
            time.sleep(1)
            self.assertEqual(len(self.windows()), 1, "a busy window was joined by a second")
        self.assertIsNone(late.poll(), "the click gave up on a window that is still there")
        os.kill(program, signal.SIGCONT)
        self.assertEqual(late.wait(20), 0, late.stdout.read())
        self.r.until(lambda: self.showing(c), 20, "the page from the late click")
        self.assertEqual(len(self.windows()), 1)
        self.assertEqual(subprocess.run(["pgrep", "-fc", f"Main.qml.*{self.r.dir}"], capture_output=True, text=True).stdout.strip(), "1")


if __name__ == "__main__":
    unittest.main()
