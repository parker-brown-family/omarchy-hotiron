"""Photograph the real Hotiron window on a private X display, for the strike workshop.
Two pictures: a page with notes ready to send, and the page that comes up after it.
Run from the repository root: python3 docs/plans/strike/shoot.py THEME [WALLPAPER]
THEME is a folder under ~/.config/omarchy/themes; the pictures go in media/THEME/."""
import sys, time, tomllib
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; sys.path.insert(0, str(ROOT))
from tests import rig as R

NAME = sys.argv[1]
THEME = Path.home() / ".config/omarchy/themes" / NAME
OUT = Path(__file__).parent / "media" / NAME; OUT.mkdir(parents=True, exist_ok=True)
WALL = THEME / "backgrounds" / (sys.argv[2] if len(sys.argv) > 2 else sorted(p.name for p in (THEME / "backgrounds").iterdir() if p.is_file())[0])
colors = tomllib.loads((THEME / "colors.toml").read_text())
R.DARK.update({k: colors[k] for k in R.DARK if k in colors and k != "mode"})
SIZE = "1280x800"

r = R.Rig(SIZE, ground=WALL)
try:
    base = (ROOT / "tests/pages/brief.html").read_text()
    nxt = r.page("garden/rafters.html", base.replace("Where the shed goes", "Two ways to cut the rafters"))
    r.cli("add", nxt, "--ask", "Which one do you want?")
    a = r.page("garden/brief.html", copy=ROOT / "tests/pages/brief.html")
    r.cli("add", a, "--ask", "Is this the spot? Then say which tree you would keep")
    r.start("open", a)
    r.until(lambda: r.js("document.readyState", a.name) == "complete", 20, "the page"); time.sleep(1.5)
    for words in ("Keep the plum, lose the hedge", "Closer to the gate", "Yes, but face it south"):
        r.key("Tab"); time.sleep(0.4); r.key("ctrl+Return"); time.sleep(0.6); r.type(words); r.key("ctrl+Return"); time.sleep(0.8)
        r.key("Escape"); time.sleep(0.4)
    r.js("window.scrollTo(0,0)", a.name); time.sleep(0.8)
    r.xdo("mousemove", "5", "790"); time.sleep(1.2)
    r.shot(OUT / "pane-before.png")
    r.cli("open", nxt, check=False)
    time.sleep(2.5); r.xdo("mousemove", "5", "790"); time.sleep(0.8)
    r.shot(OUT / "pane-after.png")
    print(r.complaints())
    import subprocess  # the wallpaper behind the pane: its middle, cut to the window's shape
    subprocess.run(["magick", str(WALL), "-gravity", "center", "-crop", "%[fx:min(w,h*1.6)]x%[fx:min(h,w/1.6)]+0+0", "+repage", "-resize", "1920x1200", "-quality", "86", str(OUT / "wallpaper.jpg")], check=True)
    (OUT / "colors.toml").write_text((THEME / "colors.toml").read_text())
    (OUT / "SOURCE").write_text(f"{NAME}: {WALL.name}, licence in the theme's own LICENSE\n")
finally:
    r.stop()
