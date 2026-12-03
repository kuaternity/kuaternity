#!/usr/bin/env python3
"""Generate canonical patch files from the kactivities scratch tree (container)."""
from pathlib import Path
import difflib
import re

BASE = Path("/tmp/kact-renamed/kactivities-4.13.3")
WORK = Path("/tmp/kact-work/kactivities-4.13.3")
OUT = Path("/workspace/packages/kactivities/patches")

GROUPS = [
    # 0001: CMake 4.x minimum-version hygiene and optional-dependency guards.
    ("0001-cmake4-and-optional-deps.patch", [
        "CMakeLists.txt",
        "cmake/modules/CheckCxxFeatures.cmake",
        "src/CMakeLists.txt",
        "src/lib/CMakeLists.txt",
        "src/lib/core/CMakeLists.txt",
        "src/service/CMakeLists.txt",
        "src/workspace/CMakeLists.txt",
    ]),
    # 0002: root-level KQt forwarding include repair.
    ("0002-repair-root-includes.patch", sorted(
        str(p.relative_to(BASE)) for p in BASE.rglob("*")
        if p.suffix in (".h", ".cpp")
        and re.search(
            r"#include <(?:KQtCore|KQtGui|KQtDBus|KQtTest|KQtDebug|"
            r"KQtAlgorithms|KQtGlobal|KQtEndian|KQtConcurrentRun|KQMatrix)>",
            p.read_text(encoding="utf-8", errors="surrogateescape"),
        )
    )),
    # 0003: QUIET keyword collateral restored by dev-mod.py.
    ("0003-restore-quiet-keyword.patch", sorted(
        str(p.relative_to(BASE)) for p in BASE.rglob("*.cmake")
        if (WORK / p.relative_to(BASE)).exists()
        and p.read_bytes() != (WORK / p.relative_to(BASE)).read_bytes()
    )),
]


def diff_file(rel):
    a = BASE / rel
    b = WORK / rel
    old = a.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True) if a.exists() else []
    new = b.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True) if b.exists() else []
    return list(difflib.unified_diff(old, new,
                                     fromfile="a/" + rel,
                                     tofile="b/" + rel,
                                     lineterm="\n"))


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

# Any other difference means the grouping is incomplete.
all_changed = set()
for p in WORK.rglob("*"):
    if not p.is_file():
        continue
    rel = str(p.relative_to(WORK))
    other = BASE / rel
    if not other.exists() or other.read_bytes() != p.read_bytes():
        all_changed.add(rel)
missing = all_changed - covered
if missing:
    raise SystemExit("uncovered changed files: " + ", ".join(sorted(missing)))
print(f"all {len(all_changed)} changed files are covered")