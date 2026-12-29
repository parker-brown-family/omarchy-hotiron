"""The real window on a private X display, worked with real keys and clicks.
Nothing reaches the desktop this runs from: Wayland is taken out of the
environment, and every program the window could start is a stand-in that logs."""
import json, os, re, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

import still  # nothing here reaches the desktop

ROOT = Path(__file__).resolve().parents[1]
FAKES = ("xdg-open", "gtk-launch", "uwsm-app", "wl-copy", "notify-send", "hyprctl", "omarchy-launch-editor", "update-desktop-database", "herdr", "t3", "tmux", "voxtype")


DARK = {"mode": "dark", "background": "#0e131b", "dark_background": "#0a0e15", "lighter_background": "#1b212c", "foreground": "#cdd1d8", "dark_foreground": "#9299a6", "bright_foreground": "#eceff4",
        "muted": "#4c566a", "accent": "#d0a862", "bright_yellow": "#ebcb8b", "green": "#8ba686", "red": "#d9636c"}
LIGHT = {"mode": "light", "background": "#eff1f5", "dark_background": "#e6e9ef", "lighter_background": "#dce0e8", "foreground": "#4c4f69", "dark_foreground": "#6c6f85", "bright_foreground": "#2d2f42",
         "muted": "#9ca0b0", "accent": "#1e66f5", "bright_yellow": "#df8e1d", "green": "#40a02b", "red": "#d20f39"}


def owner(n):
    """Whose X display this is: the process its lock names."""
    try:
        return int(Path(f"/tmp/.X{n}-lock").read_text())
    except (OSError, ValueError):
        return None


def hands_here():
    """The recogniser, where somebody on this machine has fetched it, or None."""
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return next((d for d in (cache / "hotiron/hands", cache / "squid-ivy/hands") if (d / "complete").is_file()), None)


# What stands in for dictation: it hears whatever the test says it does, and never a microphone.
VOXTYPE = """#!/bin/sh
echo "voxtype $*" >>DIR/actions
case "$1 $2" in
  "status --format") echo "{\\"class\\": \\"$(cat DIR/dictation 2>/dev/null || echo idle)\\"}";;
  "record start") echo "${3#--file=}" >DIR/said;;
  "record stop") sleep 0.3; [ -f DIR/words ] || exit 3; cat DIR/words >"$(cat DIR/said)";;
esac
"""


class Rig:
    def __init__(self, size="1080x1500", light=False, ground=None, film=None, flags="", strike=False):
        self.dir = Path(tempfile.mkdtemp(prefix="hotiron-rig-"))
        # The strike (window/Forge.qml) is off unless a test is about it: the rest are about the card it replaces.
        (self.dir / "config/hotiron").mkdir(parents=True)
        (self.dir / "config/hotiron/config.toml").write_text("" if strike else "[strike]\non = false\n")
        for d in ("bin", "run", "pages"):
            (self.dir / d).mkdir(mode=0o700)
        for f in FAKES:
            (self.dir / "bin" / f).write_text(f'#!/bin/sh\necho "{f} $*" >>{self.dir}/actions\n' + ("cat >" + str(self.dir) + "/clip\n" if f == "wl-copy" else ""))
            (self.dir / "bin" / f).chmod(0o755)
        (self.dir / "bin/omarchy-shell").write_text("#!/bin/sh\nexit 1\n"); (self.dir / "bin/omarchy-shell").chmod(0o755)
        (self.dir / "bin/voxtype").write_text(VOXTYPE.replace("DIR", str(self.dir)))
        theme = self.dir / "state/omarchy/current/theme"
        theme.mkdir(parents=True)
        (theme / "colors.toml").write_text("\n".join(f'{k} = "{v}"' for k, v in (LIGHT if light else DARK).items()))
        (theme.parent / "theme.name").write_text("paper" if light else "cosmic-hope")
        if ground:
            (theme.parent / "background").symlink_to(ground)
        self.port = self.free()
        self.env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "HYPRLAND_INSTANCE_SIGNATURE", "DISPLAY", "HOTIRON_HOME") and not k.startswith(("TD_", "CLAUDE", "CODEX", "HERDR", "TMUX", "T3CODE"))}
        self.env["HOTIRON_DELIGHT"] = str(self.dir / "bin/terminal-delight")  # a stand-in when the test puts one there, and otherwise nothing
        self.env.update(PATH=f"{self.dir}/bin:{os.environ['PATH']}", XDG_STATE_HOME=f"{self.dir}/state", XDG_RUNTIME_DIR=f"{self.dir}/run", XDG_CONFIG_HOME=f"{self.dir}/config",
                        XDG_DATA_HOME=f"{self.dir}/data", QT_QPA_PLATFORM="xcb", __GLX_VENDOR_LIBRARY_NAME="mesa", QTWEBENGINE_REMOTE_DEBUGGING=str(self.port),
                        XDG_CACHE_HOME=f"{self.dir}/cache",
                        # The camera is always the pretend one, and "voxtype" always the stand-in: no test can see or hear anybody.
                        QTWEBENGINE_CHROMIUM_FLAGS="--remote-allow-origins=* --use-fake-device-for-media-stream " + flags)
        self.x, self.env["DISPLAY"] = self.screen(size)
        if film:
            self.env["QTWEBENGINE_CHROMIUM_FLAGS"] += " " + self.film(film)
        self.size, self.app = size, None

    def film(self, name):
        """Put tests/hands/NAME.webm in front of the pretend camera, and the recogniser where the window looks for it."""
        out = self.dir / f"{name}.mjpeg"
        subprocess.run(["ffmpeg", "-v", "error", "-i", ROOT / f"tests/hands/{name}.webm", "-c:v", "mjpeg", "-q:v", "3", out], check=True)
        shutil.copytree(hands_here(), self.dir / "cache/hotiron/hands")
        card = "--use-angle=vulkan --enable-features=Vulkan " if not os.environ.get("NO_CARD") and self.vulkan() else ""
        return card + f"--ignore-gpu-blocklist --disable-gpu-compositing --use-file-for-fake-video-capture={out} "

    def vulkan(self):
        """Whether Vulkan starts on this display, asked in a program of its own: where it doesn't, the page engine told to
        use it falls over, and every fall is a crash notice on somebody's desktop (issue 2)."""
        ask = ("import ctypes as c; v = c.CDLL('libvulkan.so.1'); n, i = c.c_uint32(), c.c_void_p(); info = (c.c_uint64 * 8)(1)\n"
               "raise SystemExit(v.vkEnumerateInstanceExtensionProperties(None, c.byref(n), None) or v.vkCreateInstance(info, None, c.byref(i))"
               " or v.vkEnumeratePhysicalDevices(i, c.byref(n), None) or not n.value)")
        return any(Path("/dev/dri").glob("renderD*")) and subprocess.run([sys.executable, "-c", ask], env=self.env, capture_output=True, timeout=20).returncode == 0

    @staticmethod
    def screen(size):
        """A display numbered well away from the desktop's. Never -displayfd: it starts at :0 without
        reading the lock, and takes the socket from under the desktop's own X programs."""
        sockets = Path("/proc/net/unix").read_text()
        for n in range(170, 260):
            if f"/tmp/.X11-unix/X{n}" in sockets or Path(f"/tmp/.X{n}-lock").exists() or Path(f"/tmp/.X11-unix/X{n}").exists():
                continue
            x = subprocess.Popen(["Xvfb", f":{n}", "-screen", "0", size + "x24", "-nolisten", "tcp"], stderr=subprocess.DEVNULL)
            for _ in range(50):
                if owner(n) == x.pid and Path(f"/tmp/.X11-unix/X{n}").exists():  # ours, not one another run started just then
                    return x, f":{n}"
                if x.poll() is not None:
                    break
                time.sleep(0.1)
            else:
                x.kill()
        raise RuntimeError("no display to test on")

    @staticmethod
    def free():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    def cli(self, *a, check=True, **env):
        r = subprocess.run([ROOT / "bin/hotiron", *map(str, a)], env={**self.env, **env}, capture_output=True, text=True, timeout=60)
        assert not check or r.returncode == 0, r.stderr
        return r.stdout

    def listen(self, *a, **env):
        return subprocess.Popen([ROOT / "bin/hotiron", *map(str, a)], env={**self.env, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def page(self, name, text=None, copy=None):
        p = self.dir / "pages" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(copy, p) if copy else p.write_text(text)
        return p

    def start(self, *a):
        self.app = subprocess.Popen([ROOT / "bin/hotiron", *map(str, a)], env=self.env, stdout=open(self.dir / "out", "w"), stderr=subprocess.STDOUT)
        self.until(lambda: self.xdo("search", "--name", "^Hotiron$").strip(), 20, "the window")
        w = self.xdo("search", "--name", "^Hotiron$").split()[-1]
        width, height = self.size.split("x")
        self.xdo("windowmove", w, "0", "0", "windowsize", w, width, height, "windowfocus", w)
        time.sleep(0.8)

    def xdo(self, *a):
        return subprocess.run(["xdotool", *a], env=self.env, capture_output=True, text=True).stdout

    def key(self, *keys):
        for k in keys:
            self.xdo("key", "--clearmodifiers", k)
            time.sleep(0.12)

    def type(self, text):
        self.xdo("type", "--delay", "12", text)
        time.sleep(0.2)

    def click(self, x, y, button=1):
        self.xdo("mousemove", str(int(x)), str(int(y)))
        time.sleep(0.25)
        self.xdo("click", str(button))
        time.sleep(0.25)

    def shot(self, out):
        subprocess.run(["import", "-window", "root", str(out)], env=self.env, check=True)
        return out

    def pixel(self, x, y):
        return subprocess.run(["import", "-window", "root", "-crop", f"1x1+{x}+{y}", "-depth", "8", "txt:-"], env=self.env, capture_output=True, text=True).stdout.split("#")[-1][:6]

    def until(self, what, seconds=10, name="it"):
        end = time.time() + seconds
        while time.time() < end:
            got = what()
            if got:
                return got
            time.sleep(0.1)
        raise AssertionError(f"{name} never came; window log: {self.log()[-1500:]}")

    def log(self):
        f = self.dir / "state/hotiron/window.log"
        return f.read_text(errors="replace") if f.exists() else (self.dir / "out").read_text()

    def complaints(self):
        return [l for l in self.log().splitlines() if re.search(r"\.qml:|TypeError|ReferenceError|Cannot (assign|read)", l)]

    def actions(self):
        f = self.dir / "actions"
        return f.read_text() if f.exists() else ""

    def js(self, code, match=""):
        """Run code in the page whose address holds `match`, over the engine's own debugging port."""
        got = self.ask("Runtime.evaluate", {"expression": code, "awaitPromise": True, "returnByValue": True}, match) or {}
        return (got.get("result") or {}).get("value", (got.get("exceptionDetails") or {}).get("text"))

    def ask(self, method, params, match=""):
        """One call to the engine's debugging port, about the page whose address holds `match`."""
        try:
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json"))
        except OSError:
            return None
        tab = next((t for t in tabs if t["type"] == "page" and match in t["url"]), None)
        if not tab:
            return None
        r = subprocess.run(["node", "-e", "const w=new WebSocket(process.argv[1]);w.onopen=()=>w.send(JSON.stringify({id:1,method:process.argv[2],params:JSON.parse(process.argv[3])}));"
                            "w.onmessage=m=>{const d=JSON.parse(m.data);if(d.id===1){console.log(JSON.stringify(d.result??null));w.close()}}", tab["webSocketDebuggerUrl"], method, json.dumps(params)], capture_output=True, text=True, timeout=20)
        return json.loads(r.stdout or "null")

    def where(self, selector, match=""):
        """The middle of an element, in screen pixels."""
        got = self.js(f"(()=>{{const e=document.querySelector({json.dumps(selector)});e.scrollIntoView({{block:'center',behavior:'instant'}});const r=e.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()", match)
        spare = int(self.size.split("x")[0]) - self.js("innerWidth", match)  # a bar of three down the left when plain, else a rim on both sides
        return got[0] + (3 if spare == 3 else spare / 2), got[1] + self.top(match)

    def top(self, match=""):
        """Where the page begins: under the belt, above the foot."""
        return int(self.size.split("x")[1]) - 44 - self.js("innerHeight", match)

    def ours(self):
        """Every process still running with this rig's state folder in its environment: the window, and any
        Hotiron a test opened besides the one it started."""
        mark, found = f"XDG_STATE_HOME={self.dir}/state".encode(), []
        for d in Path("/proc").iterdir():
            if d.name.isdigit() and int(d.name) != os.getpid():
                try:
                    if mark in (d / "environ").read_bytes().split(b"\0"):
                        found.append(int(d.name))
                except OSError:
                    pass
        return found

    def stop(self):
        # Every Hotiron this rig started goes before its screen does. A window that starts after the screen has
        # gone aborts ("could not connect to display"), and Omarchy puts each abort on the person's desktop.
        if self.app and self.app.poll() is None:
            self.app.terminate()
            try:
                self.app.wait(8)
            except subprocess.TimeoutExpired:
                self.app.kill()
        for sig in [signal.SIGTERM] * 12 + [signal.SIGKILL] * 4:
            left = self.ours()
            if not left:
                break
            for pid in left:
                try:
                    os.kill(pid, sig)
                except OSError:
                    pass
            time.sleep(0.25)
        if self.x and self.x.poll() is None:
            self.x.terminate()
            try:
                self.x.wait(8)
            except subprocess.TimeoutExpired:
                self.x.kill()
        shutil.rmtree(self.dir, ignore_errors=True)
