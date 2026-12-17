"""Where the person's reading time went, in words an agent or the person can use.

A brief made with the briefing skill keeps its own record inside the file. For any
other page, and for time spent writing notes, the window keeps the seconds. A page
nobody timed is said to be untimed, never zero."""
import time
from pathlib import Path

from . import brief_format, pages, reading

NONE = "Nobody has read this with the clock running. Unknown, not zero.\n"


def brief(page):
    """The record inside a brief, or None for a page that is not one."""
    if page["kind"] != "brief":
        return None
    return reading.attention(Path(page["path"]).read_text(), brief_format)


def one(s, page):
    out, rows = [], s.attention(page["id"])
    own = brief(page)
    if own:
        out.append(reading.attention_text(own))
    elif any(r["part"] for r in rows):
        out += [f"TIME — {page['path']}\n", "On screen while the window was in use, against an estimate of 230 words a minute.\n"]
        for r in (r for r in rows if r["seen"] and r["part"]):
            need = reading.reading_ms(r["words"])
            out.append(f"  [{r['part']}] {r['title'][:60]} · {reading.clock(r['seen'] * 1000)} of ~{reading.clock(need)}" + (" · scrolled past" if r["seen"] * 1000 < reading.PASSED_SHARE * need else "") + "\n")
    else:
        out.append(NONE)
    whole = next((r["seen"] for r in rows if r["part"] == ""), 0)
    if whole:
        out.append(f"\nIn front of you for {reading.clock(whole * 1000)} in all.\n")
    wrote = sorted((r for r in rows if r["wrote"]), key=lambda r: -r["wrote"])
    if wrote:
        out.append("\nWRITING — time with a note open\n" + "".join(f"  [{r['part']}] {r['title'][:60]} · {reading.clock(r['wrote'] * 1000)}\n" for r in wrote))
    return "".join(out)


def across(s):
    """The last ninety days: which kinds of passage get read, and which projects get the time."""
    reports, spent, since = [], {}, time.time() - 90 * 86400
    for page in map(dict, s.db.execute("select * from pages where opened>? order by opened desc", (since,))):
        seen = next((r["seen"] for r in s.attention(page["id"]) if r["part"] == ""), 0)
        try:
            own = brief(page)
        except (OSError, ValueError, KeyError):
            own = None  # moved or rewritten since: it says nothing either way
        if own:
            reports.append(own)
        if seen:
            was = spent.setdefault(page["project"], [0, 0])
            was[0] += 1
            was[1] += seen
    out = reading.attention_across(reports)[0] if reports else NONE
    if spent:
        out += "\nBY PROJECT — pages timed, and the time you had them in front of you\n"
        for name, (n, secs) in sorted(spent.items(), key=lambda kv: -kv[1][1]):
            out += f"  {name:<28} {n:>4} · {reading.clock(secs * 1000)}\n"
    return out


def report(s, page=None):
    return one(s, page) if page else across(s)
