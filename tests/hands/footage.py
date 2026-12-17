"""Films for the pretend camera: a hand that raises, points, pinches, pulls, and one that only rests.

    python3 tests/hands/footage.py [SCENE ...]

The hand is the generic-hand model of the WebXR Input Profiles (MIT, (c) 2019 Amazon), drawn by three.js (MIT). Both are
fetched into a temporary folder, checked, and not kept. No camera and no person is in any of these films."""
import hashlib, http.server, io, json, os, shutil, subprocess, sys, tarfile, tempfile, threading, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
FPS = 30
PACKAGES = {"three": ("https://registry.npmjs.org/three/-/three-0.187.0.tgz", "ff540832ded0cfe919764d24a3d88f3e2a05f23303f876423e4f893841e90728"),
            "assets": ("https://registry.npmjs.org/@webxr-input-profiles/assets/-/assets-1.0.20.tgz", "30df2a2268220fc0d0e034bed1550aabdd7a2500573c5216f64fc70d59c3d91e")}
AWAY = {"gone": True, "x": .5, "y": 1.2, "pose": "relaxed"}


def ease(t):
    return t * t * (3 - 2 * t)


def film(*keys):
    """Frames from keys: (seconds to get here, what has changed by then). A key's pose is blended in from the last one."""
    frames, was = [], dict(AWAY)
    for seconds, change in keys:
        to = {**was, **change}
        for i in range(round(seconds * FPS)):
            t = (i + 1) / (seconds * FPS)
            e = ease(t) if not change.get("even") else t
            f = {k: was.get(k, v) + (v - was.get(k, v)) * e if isinstance(v, (int, float)) and not isinstance(v, bool) else v for k, v in to.items()}
            f.update(pose=was["pose"], to=to["pose"], t=e, gone=to.get("gone", False))
            frames.append(f)
        was = to
    return frames


ROOM = (2.5, {})                                                                  # an empty chair while the window gets ready
UP = [(0, {"gone": False, "x": .42, "y": 1.1, "pose": "relaxed"}), (.6, {"y": .62, "pose": "open"}), (.8, {})]  # raised, open, held still
DOWN = [(.5, {"y": 1.25, "pose": "relaxed"}), (.1, {"gone": True}), (1.5, {})]
PINCH = [(.15, {"pose": "pinch"}), (.3, {}), (.15, {"pose": "open"})]


def pull(by, seconds=.45):
    return [(.15, {"pose": "pinch"}), (.1, {}), (seconds, {"y": .62 + by, "even": True}), (.1, {"pose": "open", "y": .62 + by * 1.15, "even": True}), (.6, {"y": .62, "even": False})]


def move(dx, dy, seconds=.7):
    """So much of the page across and down, as the reader sees it. The page is spread over about a third of the picture."""
    return (seconds, {"x": .42 - dx * .326, "y": .62 + dy * .367})


def thumb(way, hold=1.2):
    side = {"pose": "thumb", "roll": -1.571 if way == "up" else 1.571, "x": .5, "y": .5}
    return [(0, {**side, "gone": False, "y": 1.3}), (.6, side), (hold, {}), (.5, {**side, "y": 1.4}), (.1, {"gone": True, "roll": 0})]


SCENES = {
    # raise, pull the page up twice with a flick, lower
    "scroll": film(ROOM, *UP, *pull(-.13), *pull(-.13), (.5, {}), *DOWN, (4, {})),
    # raise, go to the second passage, choose it, pinch again, lower the arm and talk, thumb up
    "note": film(ROOM, *UP, move(-.2, -.17), (.5, {}), *PINCH, (.5, {}), *PINCH, (.3, {}), *DOWN, *thumb("up"), (8, {})),
    "drop": film(ROOM, *UP, move(-.2, -.17), (.5, {}), *PINCH, (.5, {}), *PINCH, (.3, {}), *DOWN, *thumb("down"), (8, {})),
    # a hand that is up and moving all the time, to measure with
    "empty": film((3, {})),
    "busy": film(*UP, *[k for _ in range(3) for k in (move(-.3, -.2, .8), move(.3, .1, 1), move(0, .25, .6), move(.1, -.3, .9), move(0, 0, .6))]),
    # nothing here is meant: a hand on the desk, a cup lifted and put down, a wave, a pen, a scratch of the head
    "desk": film(ROOM, (0, {"gone": False, "x": .4, "y": 1.1, "pose": "relaxed"}), (.5, {"y": .93}), (.3, {"y": .95, "x": .42}), (.3, {"y": .92, "x": .39}), (.3, {"y": .95, "x": .42}), (.6, {}),
                 (.4, {"pose": "fist"}), (.7, {"y": .5, "x": .5}), (1.4, {}), (.7, {"y": .95, "x": .42}), (.5, {"pose": "open", "y": .55}),
                 *[(.16, {"x": x}) for x in (.25, .55, .25, .55, .25, .55)], (.4, {"y": .9, "pose": "pinch", "x": .4}), *[(.15, {"x": .4 + d, "y": .88 - d}) for d in (.02, 0, .02, 0, .03, 0)],
                 (.4, {"pose": "relaxed", "y": .3, "x": .55}), *[(.12, {"y": y}) for y in (.27, .31, .27, .31, .27, .31)], *DOWN, (2, {})),
}


def fetch(where):
    for name, (url, want) in PACKAGES.items():
        body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=60).read()
        if hashlib.sha256(body).hexdigest() != want:
            raise SystemExit(f"{url} is not the file it should be: {hashlib.sha256(body).hexdigest()}")
        with tarfile.open(fileobj=io.BytesIO(body)) as tar:
            tar.extractall(where / name, filter="data", members=[m for m in tar if m.name.startswith(("package/build/", "package/examples/jsm/", "package/dist/profiles/generic-hand/"))])


def main(names):
    with tempfile.TemporaryDirectory(prefix="hotiron-hands-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        fetch(tmp)

        class Serve(http.server.SimpleHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def translate_path(self, path):
                if path.startswith("/three/"):
                    return str(tmp / "three/package" / path[7:])
                return str(tmp / "assets/package/dist/profiles/generic-hand/right.glb" if path == "/hand.glb" else HERE / "hand.html")

            def do_POST(self):
                _, _, scene, n = self.path.split("/")
                (tmp / scene).mkdir(exist_ok=True)
                (tmp / scene / f"{int(n):05}.jpg").write_bytes(self.rfile.read(int(self.headers["Content-Length"])))
                self.send_response(200); self.send_header("Content-Length", "0"); self.end_headers()

        http_ = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve)
        threading.Thread(target=http_.serve_forever, daemon=True).start()
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
        browser = subprocess.Popen([shutil.which("chromium") or "google-chrome", "--headless=new", "--no-first-run", "--enable-unsafe-swiftshader", f"--user-data-dir={tmp}/profile", "--remote-debugging-port=0",
                                    "--remote-allow-origins=*", f"http://127.0.0.1:{http_.server_port}/"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            port = tmp / "profile/DevToolsActivePort"
            while not port.exists():
                time.sleep(.2)
            port = port.read_text().split()[0]

            def js(code):
                tab = next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")) if t["type"] == "page" and "//127.0.0.1" in t["url"])
                r = subprocess.run(["node", "-e", "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const w=new WebSocket(process.argv[1]);w.onopen=()=>w.send(JSON.stringify({id:1,method:'Runtime.evaluate',params:{expression:s,awaitPromise:true,returnByValue:true}}));"
                                    "w.onmessage=m=>{const d=JSON.parse(m.data);if(d.id===1){console.log(JSON.stringify(d.result.exceptionDetails?{error:d.result.exceptionDetails}:d.result.result?.value??null));w.close()}}})", tab["webSocketDebuggerUrl"]], input=code, capture_output=True, text=True)
                got = json.loads(r.stdout or "null")
                if isinstance(got, dict) or r.stderr:
                    print(str(got)[:600], r.stderr[:600], file=sys.stderr)
                return got
            while not js("window.ready===true"):
                time.sleep(.3)
            for name in names or SCENES:
                n = next((n for _ in range(3) if (n := js(f"film({json.dumps(name)},{json.dumps(SCENES[name])})")) == len(SCENES[name])), None)
                if n is None:
                    raise SystemExit(f"{name} could not be drawn")
                out = HERE / f"{name}.webm"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", str(tmp / name / "%05d.jpg"), "-c:v", "libvpx-vp9", "-crf", "34", "-b:v", "0", "-pix_fmt", "yuv420p", str(out)], check=True)
                print(f"{out} {n / FPS:.1f} s, {out.stat().st_size // 1024} KB")
        finally:
            browser.terminate(); browser.wait()


if __name__ == "__main__":
    main(sys.argv[1:])
