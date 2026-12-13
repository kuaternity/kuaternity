#!/usr/bin/env python3
"""Generate the canonical patch files from the polkit-kde-agent-1 scratch tree (container).
"""
from pathlib import Path
import difflib

BASE = Path("/tmp/polkit-kde-agent-1-renamed/polkit-kde-agent-1-v0.99.0")
WORK = Path("/tmp/polkit-kde-agent-1-work/polkit-kde-agent-1-v0.99.0")
OUT = Path("/workspace/packages/polkit-kde-agent-1/patches")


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
chunks = []
for rel in files:
    chunks.extend(diff_file(rel))
OUT.mkdir(parents=True, exist_ok=True)
if chunks:
    (OUT / "0001-kde4-and-polkitqt-1-paths.patch").write_text(
        "".join(chunks), encoding="utf-8", errors="surrogateescape")
    print("0001-kde4-and-polkitqt-1-paths.patch: %d file(s), %d diff lines" % (len(files), len(chunks)))
print("all %d changed files are covered" % len(files))
