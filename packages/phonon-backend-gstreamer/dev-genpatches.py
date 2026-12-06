#!/usr/bin/env python3
"""Generate the canonical patch files from the phonon-backend-gstreamer scratch tree (container).

Patch groups:
  0001-cmake4-and-optional-deps.patch : CMake 4.x minimum-version hygiene
  0002-audiosink-prefer-pulse.patch  : audio sink selection (avoid ALSA hardware locks)
"""
from pathlib import Path
import difflib

BASE = Path("/tmp/phonon-backend-gstreamer-renamed/phonon-backend-gstreamer-4.8.0")
WORK = Path("/tmp/phonon-backend-gstreamer-work/phonon-backend-gstreamer-4.8.0")
OUT = Path("/workspace/packages/phonon-backend-gstreamer/patches")


def changed_files():
    out = []
    for p in sorted(WORK.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(WORK))
        other = BASE / rel
        if not other.exists() or other.read_bytes() != p.read_bytes():
            out.append(rel)
    return out


def diff_file(rel):
    a, b = BASE / rel, WORK / rel
    old = a.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True) if a.exists() else []
    new = b.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True) if b.exists() else []
    return list(difflib.unified_diff(old, new, fromfile="a/" + rel, tofile="b/" + rel, lineterm="\n"))


files = changed_files()
OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.patch"):
    f.unlink()

groups = {
    "0001-cmake4-and-optional-deps.patch": [],
    "0002-audiosink-prefer-pulse.patch": [],
}
for rel in files:
    tgt = groups["0002-audiosink-prefer-pulse.patch"] if rel.endswith("gstreamer/devicemanager.cpp") else groups["0001-cmake4-and-optional-deps.patch"]
    tgt.extend(diff_file(rel))

for name, chunks in groups.items():
    if chunks:
        (OUT / name).write_text("".join(chunks), encoding="utf-8", errors="surrogateescape")
        print("%s: %d diff lines" % (name, len(chunks)))
    else:
        print("%s: (nothing)" % name)
print("all %d changed files are covered" % len(files))