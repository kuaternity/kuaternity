#!/usr/bin/env python3
"""Generate canonical patch files from the kde-workspace scratch tree (container)."""
from pathlib import Path
import difflib
import re

BASE = Path("/tmp/kws-renamed/kde-workspace-4.11.22")
WORK = Path("/tmp/kws-work/kde-workspace-4.11.22")
OUT = Path("/workspace/packages/kde-workspace/patches")

# 0001 owns the top-level CMakeLists.txt (CMake 4.5 minimum, optional
# dependency downgrades, gutted subdirectories, KWin options, Kuaternity
# defines) plus every CMakeLists.txt that only gained a KDE4_BUILD_TESTS
# guard.
TEST_GUARD_FILES = sorted(
    str(p.relative_to(BASE)) for p in BASE.rglob("CMakeLists.txt")
    if re.search(r"^\s*add_subdirectory\s*\(\s*[^)]*test[^)]*\s*\)\s*$",
                 p.read_text(), re.I | re.M)
)
GROUP_0001 = ["CMakeLists.txt"] + [f for f in TEST_GUARD_FILES if f != "CMakeLists.txt"]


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
    a = BASE / rel
    b = WORK / rel
    old = a.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True) if a.exists() else []
    new = b.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True) if b.exists() else []
    return list(difflib.unified_diff(old, new,
                                     fromfile="a/" + rel,
                                     tofile="b/" + rel,
                                     lineterm="\n"))


GROUPS = [
    # 0001: CMake 4.x minimum version, optional deps, gutted subdirs, kwin flags.
    ("0001-cmake4-and-optional-deps.patch", GROUP_0001),
    # 0002: QUIET keyword collateral restored by dev-mod.py (cmake modules).
    ("0002-restore-quiet-keyword.patch",
     [f for f in changed_files() if f.endswith(".cmake")]),
    # 0003: knewstuff3 guards, per-target CMake edits, root-include repair.
    ("0003-kdewebkit-kns-and-guards.patch",
     [f for f in changed_files()
      if f not in GROUP_0001 and not f.endswith(".cmake")]),
]

OUT.mkdir(parents=True, exist_ok=True)
covered = set()
for name, files in GROUPS:
    chunks = []
    for rel in files:
        if rel in covered:
            raise SystemExit(f"duplicate path in patch groups: {rel}")
        covered.add(rel)
        chunks.extend(diff_file(rel))
    if chunks:
        (OUT / name).write_text("".join(chunks), encoding="utf-8", errors="surrogateescape")
        print(f"{name}: {len(files)} file(s), {len(chunks)} diff lines")

missing = set(changed_files()) - covered
if missing:
    raise SystemExit("uncovered changed files: " + ", ".join(sorted(missing)))
print(f"all {len(covered)} changed files are covered")