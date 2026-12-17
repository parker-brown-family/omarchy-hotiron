"""Pictures for the README and for looking at: invented pages, on the private display. film.py OUT_DIR"""
import sys, time
from pathlib import Path
from rig import ROOT, Rig

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
PAGES = [("garden", "beds.md", "# Where the beans go\n\nBeans fix the soil, so they go in **before** the cabbages.\n\n- [x] dig the long bed\n- [ ] buy string\n", "Which bed gets the beans?", "Claude"),
         ("band", "setlist.html", "<title>Saturday's set list</title><style>body{font:20px/1.6 sans-serif;margin:60px;background:#f7f2e8;color:#2c241b}</style><h1>Saturday's set list</h1><p>Forty minutes, nine songs, two in G.</p>", "Cut one song", "Codex"),
         ("shop", "price.html", "<title>Two prices for the workshop</title><style>body{font:20px/1.6 sans-serif;margin:60px;background:#10231c;color:#e6efe9}</style><h1>Two prices for the workshop</h1><p>Forty fills the room. Sixty pays for the hall.</p>", "Pick one of the two prices", "Claude")]
for light in (False, True):
    for size in ("1080x1500", "1600x1000", "700x560"):
        r, tag = Rig(size, light), f"{'light' if light else 'dark'}-{size}"
        try:
            for folder, name, text, ask, agent in PAGES:
                last = r.page(f"{folder}/{name}", text); r.cli("add", last, "--ask", ask, "--agent", agent)
            shed = r.page("shed/shed.html", copy=ROOT / "tests/pages/brief.html")
            r.cli("add", shed, "--ask", "Say whether the plum tree moves", "--agent", "Claude")
            r.start("open", shed); r.until(lambda: r.js("!!window.BriefNotes", shed.name), 20, "the page"); time.sleep(1.5)
            r.click(*r.where("#sec-finding .note-btn", shed.name)); r.type("What about the east side?"); r.shot(out / f"{tag}-note.png"); r.key("ctrl+Return"); time.sleep(1.2)
            r.key("Escape"); time.sleep(0.6); r.js("scrollTo(0,0)", shed.name); time.sleep(1.2); r.shot(out / f"{tag}-page.png")
            r.key("Escape"); time.sleep(0.8); r.shot(out / f"{tag}-belt.png")
            r.key("slash"); r.type("bean"); time.sleep(0.9); r.shot(out / f"{tag}-find.png"); r.key("Escape", "Escape")
            r.key("F1"); time.sleep(0.5); r.shot(out / f"{tag}-keys.png")
            print(tag, r.complaints())
        finally:
            r.stop()
