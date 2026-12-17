#!/usr/bin/env python3
"""Copy the brief file format out of agent-skills, unchanged, so Artifactory and
the briefing skill agree on what a save may touch.

  tools/vendor-briefing.py ~/path/to/agent-skills [--check]

reading.py and forward.js (what brings a noted passage forward) are copied whole. From brief.py only the format is taken: the names in
WANTED, as written there, in the order they stand."""
import ast, subprocess, sys
from pathlib import Path

WANTED = ["SAFE_ID", "MIRROR", "CONTENT", "VOID_TAGS", "Refusal", "digest", "encode", "Page", "Content",
          "content_revision", "Scripts", "island", "notes", "atomic"]
HEAD = '''"""The brief file format, copied from the briefing skill by tools/vendor-briefing.py.
Do not edit: change it there and run the tool again. MIT, Parker Brown.
Source: agent-skills %s, briefing/scripts/brief.py"""
import hashlib
import json
import os
import re
import tempfile
from html.parser import HTMLParser


def read(path):
    return path.read_bytes().decode('utf-8')


'''


def build(skills):
    source = (skills / "briefing/scripts/brief.py").read_text()
    commit = subprocess.run(["git", "-C", str(skills), "log", "-1", "--format=%H", "--", "briefing/scripts/brief.py"],
                            capture_output=True, text=True, check=True).stdout.strip()
    lines, out, found = source.splitlines(keepends=True), HEAD % commit, set()
    for node in ast.parse(source).body:
        name = getattr(node, "name", None) or (node.targets[0].id if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) else None)
        if name in WANTED:
            found.add(name)
            out += "".join(lines[node.lineno - 1:node.end_lineno]) + ("\n\n" if hasattr(node, "name") else "")
    if found != set(WANTED):
        sys.exit("missing from brief.py: " + ", ".join(sorted(set(WANTED) - found)))
    return {"lib/artifactory/brief_format.py": out.rstrip() + "\n", "lib/artifactory/reading.py": (skills / "briefing/scripts/reading.py").read_text(),
            "web/forward.js": (skills / "decision-brief/assets/forward.js").read_text()}


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    here = Path(__file__).resolve().parents[1]
    stale = [n for n, text in build(Path(sys.argv[1]).expanduser()).items()
             if not (here / n).exists() or (here / n).read_text() != text]
    if "--check" in sys.argv:
        sys.exit(("out of date: " + ", ".join(stale)) if stale else 0)
    for n, text in build(Path(sys.argv[1]).expanduser()).items():
        (here / n).write_text(text)
    print("updated" if stale else "already current")
