"""Where the window lives on the desktop, and going back there each time it is called up.

The person keeps a place with Ctrl+Shift+H in the window: its screen, its workspace, the side of the screen it stands
on and its size. That is written to place.json in the state folder. When the window opens, or is called up with the
`hotiron` command (Super+H), it goes back there. Hyprland's tiling does the rest: the window is made one half of the
workspace's first split, on the kept side, and that split is moved until the window is its kept size, so the other
windows make room. A window the person has floated is left where they put it."""
import json, time

from . import doors

STEP = 0.06  # Hyprland lays the windows out again after each command; read the result after this long


def hypr(*words):
    code, out, _ = doors.run(["hyprctl", *words], seconds=3)
    return out if code == 0 else ""


def listing(what):
    try:
        return json.loads(hypr(what, "-j")) or []
    except ValueError:
        return []


def dispatch(lua):
    ok = hypr("dispatch", lua).strip() == "ok"
    time.sleep(STEP)
    return ok


def window(pid, clients=None):
    return next((c for c in (clients if clients is not None else listing("clients")) if c.get("pid") == pid and c.get("mapped", True)), None)


def area(m):
    """The part of a monitor windows are laid out in, in the desktop's own units."""
    w, h = m["width"], m["height"]
    if m.get("transform", 0) % 2:
        w, h = h, w
    s = m.get("scale") or 1
    r = m.get("reserved") or [0, 0, 0, 0]
    return m["x"] + r[0], m["y"] + r[1], round(w / s) - r[0] - r[2], round(h / s) - r[1] - r[3]


def under(pid):
    """Where on its screen the window stands, and that screen's size, in the desktop's own units. The strike draws the
    piece of the wallpaper the window covers from this. None when Hyprland can't say."""
    c = window(pid)
    m = c and next((m for m in listing("monitors") if m.get("id") == c.get("monitor")), None)
    if not m:
        return None
    _, _, w, h = area({**m, "reserved": None})
    return {"x": c["at"][0] - m["x"], "y": c["at"][1] - m["y"], "width": w, "height": h}


def touching(c, a, slack=40):
    (x, y), (w, h), (ax, ay, aw, ah) = c["at"], c["size"], a
    return {"top": y - ay <= slack, "bottom": ay + ah - (y + h) <= slack, "left": x - ax <= slack, "right": ax + aw - (x + w) <= slack}


def side_of(c, a):
    """The side of the screen a window stands on: across the top or the bottom, or down the left or the right.
    None when it fills the screen or sits in the middle."""
    t = touching(c, a)
    if t["left"] and t["right"] and t["top"] != t["bottom"]:
        return "top" if t["top"] else "bottom"
    if t["top"] and t["bottom"] and t["left"] != t["right"]:
        return "left" if t["left"] else "right"
    return None


def load(path):
    try:
        home = json.loads(path.read_text())
        return home if isinstance(home, dict) and home.get("monitor") else None
    except (OSError, ValueError):
        return None


TOWARD = {"top": "u", "bottom": "d", "left": "l", "right": "r"}
SAID = {"top": "the top of", "bottom": "the foot of", "left": "the left of", "right": "the right of"}


def remember(pid, path):
    """Keep where the window is now. Returns what to tell the person, and whether it worked."""
    c = window(pid)
    if not c:
        return "Hotiron can't see its own window, so nothing was kept", False
    if c.get("floating"):
        return "Hotiron is floating. Put it back in the tiles first, then keep its place", False
    m = next((m for m in listing("monitors") if m.get("id") == c.get("monitor")), None)
    if not m:
        return "Hotiron can't tell which screen it is on, so nothing was kept", False
    side = side_of(c, area(m))
    home = {"monitor": m["name"], "workspace": str(c["workspace"]["name"]), "side": side, "size": c["size"]}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(home) + "\n")
    tmp.replace(path)
    upright = bool(m.get("transform", 0) % 2)
    screen = "the upright screen" if upright else "this screen"
    where = (SAID[side] + " " + screen) if side else screen
    return f"Hotiron will open at {where}, this size, until you keep another place", True


def steps(c, side, a):
    """The next layout command that brings the window to its side, or None when it is there."""
    if side_of(c, a) == side:
        return None
    t = touching(c, a)
    across = side in ("top", "bottom")
    spans = t["left"] and t["right"] if across else t["top"] and t["bottom"]
    if not spans:  # split the other way: one beside the other instead of one over the other
        return 'hl.dsp.layout("togglesplit")'
    return f'hl.dsp.window.swap({{ direction = "{TOWARD[side]}" }})'


def go_home(pid, path, wait=0.0):
    """Bring the window back to its kept place, and give it the keyboard. False when there is no place kept,
    or the window was not found; then the caller focuses it the plain way."""
    home = load(path)
    if not home:
        return False
    end = time.monotonic() + wait
    while not (c := window(pid)) and time.monotonic() < end:
        time.sleep(0.1)
    if not c:
        return False
    me = f'address:{c["address"]}'
    if c.get("floating"):
        return dispatch(f'hl.dsp.focus({{ window = "{me}" }})')
    mons = {m["name"]: m for m in listing("monitors")}
    if home["monitor"] in mons and str(c["workspace"]["name"]) != home["workspace"]:
        dispatch(f'hl.dsp.window.move({{ workspace = {json.dumps(home["workspace"])}, follow = true, window = "{me}" }})')
    dispatch(f'hl.dsp.focus({{ window = "{me}" }})')
    side, size = home.get("side"), home.get("size")
    if not side:
        return True
    clients = listing("clients")
    c = window(pid, clients)
    if not c:
        return True
    others = [o for o in clients if o is not c and o.get("workspace", {}).get("id") == c["workspace"]["id"] and not o.get("floating") and o.get("mapped", True)]
    if not others:
        return True  # alone on its workspace, it fills it
    m = next((m for m in mons.values() if m.get("id") == c.get("monitor")), None)
    if not m:
        return True
    a = area(m)
    dispatch('hl.dsp.layout("movetoroot")')
    for _ in range(4):
        c = window(pid)
        if not c or not (cmd := steps(c, side, a)):
            break
        dispatch(cmd)
        dispatch('hl.dsp.layout("movetoroot")')
    if c and size:
        w, h = (c["size"][0], size[1]) if side in ("top", "bottom") else (size[0], c["size"][1])
        dispatch(f'hl.dsp.window.resize({{ x = {int(w)}, y = {int(h)}, relative = false, window = "{me}" }})')
    return True
