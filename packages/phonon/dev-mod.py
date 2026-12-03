#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the phonon 4.9.1 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/phonon/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/phonon-work/phonon-4.9.1")


def edit(rel, old, new, count=1):
    p = ROOT / rel
    s = p.read_text()
    n = s.count(old)
    if n < count:
        raise SystemExit(f"MISSING in {rel}: {old[:90]!r} (found {n}, want {count})")
    p.write_text(s.replace(old, new, count if count else -1))


def rewrite(rel, fn):
    p = ROOT / rel
    s = p.read_text()
    s2 = fn(s)
    if s2 != s:
        p.write_text(s2)


# ---- CMake 4.x minimum-version hygiene --------------------------------
for p in sorted(ROOT.rglob("CMakeLists.txt")) + sorted(ROOT.rglob("*.cmake")):
    rewrite(str(p.relative_to(ROOT)),
            lambda s: re.sub(r"cmake_minimum_required\s*\(\s*VERSION\s+(?:2\.[0-9]+(?:\.[0-9]+)?)(?:\s+FATAL_ERROR)?\s*\)",
                             "cmake_minimum_required(VERSION 3.10)", s))

# Some KDE 4 trees have no cmake_minimum_required at all (e.g. konsole, whose
# top-level file starts straight at project()); CMake 4 refuses to configure
# those.  Prepend the call to the top-level CMakeLists.txt only.
def ensure_minimum(rel):
    p = ROOT / rel
    if not p.is_file():
        return
    txt = p.read_text()
    if "cmake_minimum_required" in txt:
        return
    p.write_text("cmake_minimum_required(VERSION 3.10)\n\n" + txt)
    print("  added cmake_minimum_required(VERSION 3.10) to " + rel)

ensure_minimum("CMakeLists.txt")

# Belt and braces: any subdirectory CMakeLists.txt whose minimum is still below
# 3.5 (spaces inside the parentheses defeat a naive rewrite) is also fixed, and
# any that has none gets one, because CMake 4 rejects every one of them.
for p in sorted(ROOT.rglob("CMakeLists.txt")):
    txt = p.read_text()
    if "cmake_minimum_required" not in txt:
        p.write_text("cmake_minimum_required(VERSION 3.10)\n\n" + txt)
        print("  added cmake_minimum_required to " + str(p.relative_to(ROOT)))
    else:
        p.write_text(re.sub(r"cmake_minimum_required\s*\(\s*VERSION\s+(?:2\.[0-9]+(?:\.[0-9]+)?)(?:\s+FATAL_ERROR)?\s*\)",
                            "cmake_minimum_required(VERSION 3.10)", txt))

# ============================================================================
# phonon 4.9.1 - Kuaternity scratch edits
# ============================================================================

# ---- rename collateral: QUIET -> KQUIET ----------------------------------
# rename_kqt.py rewrote the "QUIET" keyword inside Phonon's own CMake
# buildsystem (PhononConfig.cmake.in in particular), so
# find_package(... CONFIG KQUIET) is emitted and every consumer configure dies
# with "find_package called with invalid argument KQUIET".  Same class of
# collateral as kdelibs' 0002 patch.
for _p in sorted(ROOT.rglob("*.cmake")) + sorted(ROOT.rglob("*.cmake.in")):
    _t = _p.read_text()
    _n = _t.count("KQUIET")
    if _n:
        _p.write_text(_t.replace("KQUIET", "QUIET"))
        print("  restored QUIET (%d) in %s" % (_n, _p.relative_to(ROOT)))

# PhononConfig.cmake.in is also installed as-is; make sure the generated copy
# in the build tree is not the source of truth for the install rule.
_p = ROOT / "PhononConfig.cmake.in"
if _p.is_file():
    _t = _p.read_text()
    _t = _t.replace("CONFIG KQUIET", "CONFIG QUIET")
    _p.write_text(_t)
    print("  restored QUIET in PhononConfig.cmake.in")

print("phonon scratch modifications applied")
