#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kmix 4.14.3 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/kmix/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/kmix-work/kmix-4.14.3")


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

print("kmix scratch modifications applied")

# ============================================================================
# kmix 4.14.3 - Kuaternity scratch edits
# ============================================================================

# ---- 0001: gut doc/ (DocBook toolchain is not built) ----------------------
import shutil
_doc = ROOT / "doc"
if _doc.is_dir():
    shutil.rmtree(_doc)
    print("  gutted doc/ (meinproc4/DocBook unavailable)")
edit("CMakeLists.txt", "add_subdirectory( doc )\n", "")

# ---- 0001: Phonon is optional and must not become mandatory --------------
# kmix's MediaController uses Phonon for the MPRI2 backend; the comment in
# upstream CMakeLists already explains ${KDE4_PHONON_LIBS} stays empty without
# find_package().  Keep it that way: the Kuaternity Phonon is a KQt4 library and
# FindPhonon4 is available via KDELIBS, but the MPRI2 mixer needs the
# DBusMediaPlayer interface (kmix-kmix branch) we do not build.
edit("CMakeLists.txt",
     "# Do not yet REQUIRE Phonon. Hint: As long as we do not find_package(), ${KDE4_PHONON_LIBS} will be empty below, but that should not hurt.\n"
     "#find_package(Phonon REQUIRED)\n",
     "# Do not yet REQUIRE Phonon. Hint: As long as we do not find_package(), ${KDE4_PHONON_LIBS} will be empty below, but that should not hurt.\n"
     "#find_package(Phonon REQUIRED)\n"
     "# Kuaternity: keep Phonon optional. kmix's MediaController only needs it\n"
     "# for the MPRI2 (DBusMediaPlayer) backend; the KDelibs Phonon 4.9.1 that\n"
     "# KQt builds is found, but the media-player2 DBus interface it would talk\n"
     "# to belongs to the host audit stack, not to this desktop.\n")

# ---- 0001: ALSA is required; make the failure message clear ---------------
# alsa_configure_file() comes from kdelibs' FindAlsa.cmake.  If libasound2 is
# missing HAVE_LIBASOUND2 stays unset and no mixer backend is compiled at all,
# so kmix would build but show no devices.  Make that state fatal instead.
edit("CMakeLists.txt",
     "find_package(Alsa)\n",
     "find_package(Alsa)\n"
     "if (NOT HAVE_LIBASOUND2)\n"
     "  message(FATAL_ERROR \"libasound2 not found - kmix has no mixer backend without it\")\n"
     "endif (NOT HAVE_LIBASOUND2)\n")

# ---- 0001: the KCM (systemsettings module) needs libs/ui ----------------
# Upstream installs kmix as a kconfig module only when the
# kmix settings KCM exists; nothing to do here, just document that the
# *.rc file and the desktop files are installed from the top-level list.

print("kmix scratch modifications applied")
