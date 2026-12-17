"""What hands cost: looks a second, delay and processor time, from the real window and a pretend camera.

    python3 tests/hands/measure.py [--no-card]

Processor time is every process of the window's, from /proc, as a share of one core. Delay is from the moment the browser
says the frame was captured to the moment the window has drawn it. A real camera adds its own exposure and cable, and the
monitor its own wait: neither is in these numbers."""
import os, re, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if "--no-card" in sys.argv:
    os.environ["NO_CARD"] = "1"
from rig import Rig
from test_hands import ROWS

TICK = os.sysconf("SC_CLK_TCK")


def family(root):
    kids = {}
    for p in Path("/proc").glob("[0-9]*/stat"):
        try:
            s = p.read_text(); rest = s.rsplit(")", 1)[1].split()
            kids.setdefault(int(rest[1]), []).append((int(p.parent.name), int(rest[11]) + int(rest[12])))
        except OSError:
            pass
    out, todo = {}, [root]
    while todo:
        for pid, ticks in kids.get(todo.pop(), []):
            out[pid] = ticks; todo.append(pid)
    return out


def memory(pids):
    total = 0
    for p in pids:
        try:
            total += int(re.search(r"^Pss:\s+(\d+)", Path(f"/proc/{p}/smaps_rollup").read_text(), re.M)[1])
        except (OSError, TypeError):
            pass
    return total // 1024


def part(pid):
    """Which of the window's processes this is."""
    try:
        a = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").replace("\0", " ")
    except OSError:
        return "gone"
    kind = re.search(r"--type=(\S+)", a)
    return {"renderer": "a page or the camera view"}.get(kind[1], kind[1]) if kind else "the window itself" if "Main.qml" in a else "the desk"


def spend(r, name, seconds=12):
    a, t = family(r.app.pid), time.time(); time.sleep(seconds)
    b, dt = family(r.app.pid), time.time() - t
    print(f"{name:34} {sum(b[p] - a.get(p, 0) for p in b) / TICK / dt * 100:6.1f}% of one core   {len(b):2} processes   {memory(b):5} MB", flush=True)
    each = sorted(((b[p] - a.get(p, 0)) / TICK / dt * 100, part(p)) for p in b)[::-1]
    print("      " + ", ".join(f"{who} {n:.0f}%" for n, who in each if n >= 1), flush=True)


def run(film, states):
    r = Rig(film=film)
    try:
        page = r.page("seeds.html", ROWS); r.start("open", page)
        r.until(lambda: r.js("document.readyState", page.name) == "complete", 20); time.sleep(4)
        if "before" in states: spend(r, "hands never turned on")
        r.key("ctrl+h"); t = time.time()
        r.until(lambda: r.js("!!document.querySelector('video').srcObject", "http://h."), 40, "the camera"); print(f"  {film}: {time.time() - t:.1f} s from the key to the camera", flush=True); time.sleep(3)
        spend(r, states["on"], 15)
        r.key("Escape"); time.sleep(4); spend(r, "turned off again")
        print("  " + "\n  ".join(re.findall(r"hands: .*", r.log())), flush=True)
    finally:
        r.stop()


if __name__ == "__main__":
    print("load average", os.getloadavg(), "cores", os.cpu_count())
    run("busy", {"before": 1, "on": "on, a hand moving all the time"})
    run("empty", {"on": "on, nobody in the picture"})
    print("load average", os.getloadavg())
