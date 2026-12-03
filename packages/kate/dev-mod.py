#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kate 4.14.3 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/kate/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/kate-work/kate-4.14.3")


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
# kate 4.14.3 - Kuaternity scratch edits (see the scaffold for the common ones)
# ============================================================================
import re as _re

# ---- doc/ handbook -----------------------------------------------------
# doc/ contains only kde4_create_handbook()/kde4_create_manpage() targets that
# need the DocBook XSL toolchain and meinproc4, both gutted in Kuaternity.
for _p in ("doc/kate/CMakeLists.txt", "doc/kwrite/CMakeLists.txt",
           "doc/ktexteditor/CMakeLists.txt"):
    if (ROOT / _p).is_file():
        _txt = (ROOT / _p).read_text()
        (ROOT / _p).write_text(
            "if(WITH_KDOCTOOLS)\n" + _txt + "\nendif(WITH_KDOCTOOLS)\n")
        print("  gated doc file " + _p)

edit("CMakeLists.txt", "macro_optional_add_subdirectory (doc)\n",
     "if(WITH_KDOCTOOLS)\n"
     "macro_optional_add_subdirectory (doc)\n"
     "else(WITH_KDOCTOOLS)\n"
     '  message(STATUS "Kuaternity: DocBook toolchain gutted; skipping doc/")\n'
     "endif(WITH_KDOCTOOLS)\n")

# tests/ contains plain executables that ignore KDE4_BUILD_TESTS
edit("CMakeLists.txt", "macro_optional_add_subdirectory (tests)\n",
     "if(KDE4_BUILD_TESTS)\n"
     "macro_optional_add_subdirectory (tests)\n"
     "endif(KDE4_BUILD_TESTS)\n")

# ---- bare "ktexteditor" link lines -------------------------------------
# Several addons link the bare library name ktexteditor (kate's own component).
# kdelibs 4.14.38 ships libktexteditor.so in /opt/kuaternity/lib, but nothing
# puts that directory on the linker search path for these MODULE targets, so
# mold aborts with "library not found: ktexteditor".  Add it once at the top
# level; CMake propagates link_directories() to every subdirectory afterwards.
edit("CMakeLists.txt", "include (KDE4Defaults)\ninclude (MacroLibrary)\n",
     "include (KDE4Defaults)\n"
     "include (MacroLibrary)\n"
     "# Kuaternity: kate's addons link the bare name \"ktexteditor\"; make the\n"
     "# Kuaternity lib dir explicit so mold can resolve it.\n"
     "link_directories(${LIB_INSTALL_DIR})\n")

# ---- C++17 abs(uint) ambiguity -----------------------------------------
# part/view/kateviewhelpers.cpp calls abs() on an unsigned int.  C++17 removed
# the <cstdlib> abs(int) overload set that made this unambiguous in C++03, so
# g++ 16 rejects it with "call of overloaded 'abs(uint)' is ambiguous".  Both
# operands are unsigned, so both need an explicit cast.
edit("part/view/kateviewhelpers.cpp",
     "int diff = abs(realLine - currentLine);",
     "int diff = abs(static_cast<int>(realLine) - static_cast<int>(currentLine));")

# ---- knewstuff3 (libattica) -------------------------------------------
# kdelibs skips knewstuff3 because no Qt4 libattica exists in the Kuaternity
# repository, so <knewstuff3/downloaddialog.h> and <knewstuff3/uploaddialog.h>
# are not installed (only a dangling KDE/KNS3 forwarding header is).  Kate's
# snippet browser uses them for "Get New Snippets"/"Upload"; stub both slots out
# instead of re-adding attica, and drop the dangling link entry.
_sv = "part/snippet/snippetview.cpp"
edit(_sv,
     "#include <KNS3/DownloadDialog>\n#include <knewstuff3/uploaddialog.h>\n", "")

for _sig, _cmt in (
        ("void SnippetView::slotGHNS()",
         "// Kuaternity: knewstuff3/libattica unavailable; no online snippets."),
        ("void SnippetView::slotSnippetToGHNS()",
         "// Kuaternity: knewstuff3/libattica unavailable; no snippet upload.")):
    p = ROOT / _sv
    t = p.read_text()
    i = t.index(_sig)
    end = t.index("\n}\n", i) + 3
    p.write_text(t[:i] + _sig + "\n{\n    " + _cmt + "\n}\n" + t[end:])
    print("  stubbed " + _sig)

edit("part/CMakeLists.txt",
     "  ${KDE4_KCMUTILS_LIBS} ${KDE4_KTEXTEDITOR_LIBS} ${KQT_QTSCRIPT_LIBRARY} ${KDE_4_4_LIBS_NEEDED} ${KDE4_KNEWSTUFF3_LIBS}",
     "  ${KDE4_KCMUTILS_LIBS} ${KDE4_KTEXTEDITOR_LIBS} ${KQT_QTSCRIPT_LIBRARY} ${KDE_4_4_LIBS_NEEDED}")
# ---- tests --------------------------------------------------------------
# kate *forces* KDE4_BUILD_TESTS ON, which overrides the -D...=OFF the PKGBUILD
# passes and drags in QTest-based executables that <KQTest> cannot satisfy (the
# forked KQt has no KQTest module).  Keep the cache entry but default it OFF.
edit("CMakeLists.txt",
     'set (KDE4_BUILD_TESTS "ON" CACHE "BOOL" "Enable building of tests" FORCE)',
     'set (KDE4_BUILD_TESTS "OFF" CACHE "BOOL" "Enable building of tests" FORCE)')

print("kate scratch modifications applied")
