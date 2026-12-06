#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the poppler 0.59.0 Qt4 build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py; this script adds only the Kuaternity
compatibility/gutting changes that become packages/poppler-qt4/patches/*.patch.

Why this package exists at all: okular's PDF generator needs
**poppler-qt4** (the Qt 4 bindings of poppler) and Arch dropped it, so the
bindings are built here from poppler 0.59.0 - the last release that still
ships them - against the isolated Kqt.  Okular 4.14.3 only probes for
features up to HAVE_POPPLER_0_28, so 0.59 covers everything it can use.
"""
from pathlib import Path
import re
import shutil

ROOT = Path("/tmp/poppler-qt4-work/poppler-0.59.0")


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


# ---- CMake 4.x hygiene ----------------------------------------------------
# The top-level file calls cmake_minimum_required() *after* project(), which
# CMake 4 rejects outright.  Move it to the top (as 3.10).
_top = ROOT / "CMakeLists.txt"
_s = _top.read_text()
_s = _s.replace("project(poppler)\n\ncmake_minimum_required(VERSION 3.1.0 FATAL_ERROR)\n",
                "cmake_minimum_required(VERSION 3.10)\n\nproject(poppler)\n")
if "cmake_minimum_required" not in _s.split("project(")[0]:
    _s = "cmake_minimum_required(VERSION 3.10)\n\n" + _s
_top.write_text(_s)

for p in sorted(ROOT.rglob("CMakeLists.txt")):
    txt = p.read_text()
    head = txt.split("project(")[0]
    if "cmake_minimum_required" not in head:
        p.write_text("cmake_minimum_required(VERSION 3.10)\n\n" + txt)
        print("  added cmake_minimum_required to " + str(p.relative_to(ROOT)))
    else:
        p.write_text(re.sub(r"cmake_minimum_required\s*\(\s*VERSION\s+(?:[0-3]\.[0-9]+(?:\.[0-9]+)?)(?:\s+FATAL_ERROR)?\s*\)",
                            "cmake_minimum_required(VERSION 3.10)", txt))

# ---- QUIET restoration (rename collateral) --------------------------------
# rename_kqt.py rewrites CMake keywords containing Q: `find_package(ECM 1.6.0
# QUIET NO_MODULE)` becomes KQUIET.  Restore every occurrence in the build
# files; this is the same group-0003 pattern used by kdelibs/kactivities.
for p in sorted(ROOT.rglob("*.cmake")) + sorted(ROOT.rglob("CMakeLists.txt")):
    txt = p.read_text()
    fixed = txt.replace("KQUIET", "QUIET").replace("KQUIETLY", "QUIETLY")
    if fixed != txt:
        p.write_text(fixed)
        print("  restored QUIET in " + str(p.relative_to(ROOT)))

# ---- Ancient CMake policies CMake 4 refuses to honour ---------------------
# cmake/modules/PopplerDefaults.cmake pins CMP0002/CMP0011 to OLD, which
# CMake 4 rejects as a hard error.  The only reason upstream wanted them is
# duplicate target names in the test programs, and those are gutted below.
edit("cmake/modules/PopplerDefaults.cmake",
     "# CMake policy #0002: we can have multiple targets with the same name (for the unit tests)\n"
     "cmake_policy(SET CMP0002 OLD)\n"
     "# CMake policy #0011 (>= 2.6.3): make policy changes (as done here) taking effect for all the tree\n"
     "if(POLICY CMP0011)\n"
     "    cmake_policy(SET CMP0011 OLD)\n"
     "endif(POLICY CMP0011)\n",
     "# Kuaternity: CMP0002/CMP0011 OLD are rejected by CMake 4; upstream only\n"
     "# needed them for duplicate target names in the test programs, which are\n"
     "# not built here.\n")

# ---- Put kdelibs' CMake modules on the module path -----------------------
# The `set(CMAKE_MODULE_PATH ...)` line overwrites any -D value, so
# find_package(KQt4) cannot see /opt/kuaternity/share/apps/cmake/modules/
# FindKQt4.cmake.  Append the Kuaternity module directory to the list.
edit("CMakeLists.txt",
     "set(CMAKE_MODULE_PATH ${CMAKE_SOURCE_DIR}/cmake/modules)\n",
     "set(CMAKE_MODULE_PATH ${CMAKE_SOURCE_DIR}/cmake/modules\n"
     "                      ${CMAKE_INSTALL_PREFIX}/share/apps/cmake/modules)\n")

# ---- Legacy Qt4 variable names the qt4 frontend expects -------------------
# rename_kqt.py turned QT4_INCLUDE_DIR / QT4_DEFINITIONS / QT4_Q*_LIBRARY into
# KQT4_*, and kdelibs' FindKQt4.cmake only exports the KQT_* spellings
# (KQT_INCLUDE_DIR, KQT_QTCORE_LIBRARY, ...).  Bridge the gap here so the
# qt4/src/CMakeLists.txt include/link lines resolve against /opt/kuaternity.
edit("CMakeLists.txt",
     "if(KQT4_FOUND)\n  add_subdirectory(qt4)\nendif()\n",
     "# Kuaternity: bridge the KQT_* names kdelibs' FindKQt4.cmake exports to the\n"
     "# KQT4_* names the renamed qt4 frontend reads.\n"
     "if(KQT4_FOUND)\n"
     "  set(KQT4_INCLUDE_DIR ${KQT_INCLUDE_DIR})\n"
     "  set(KQT4_DEFINITIONS \"\")\n"
     "  find_library(KQT4_QTCORE_LIBRARY NAMES KQtCore HINTS \"${KQT_INSTALL_LIBS}\")\n"
     "  find_library(KQT4_QTGUI_LIBRARY  NAMES KQtGui  HINTS \"${KQT_INSTALL_LIBS}\")\n"
     "  find_library(KQT4_QTXML_LIBRARY  NAMES KQtXml  HINTS \"${KQT_INSTALL_LIBS}\")\n"
     "endif()\n"
     "if(KQT4_FOUND)\n  add_subdirectory(qt4)\nendif()\n")

# ---- Do not build the standalone test programs ---------------------------
# test/ builds pdf-fullrewrite and perf-test, which nobody needs; okular only
# links libpoppler-qt4 + libpoppler.
edit("CMakeLists.txt", "add_subdirectory(test)\n", "")

# ---- Gut the Qt4 tests and demos -----------------------------------------
# Both are consumers of the library (they need more Qt4 than the container
# has and they need the renamed but un-installed capitalized forwarding
# headers).  okular only links libpoppler-qt4, so neither is built.
edit("qt4/CMakeLists.txt",
     "add_subdirectory(src)\nadd_subdirectory(tests)\nadd_subdirectory(demos)\n",
     "add_subdirectory(src)\n")

# ---- Provide MacroAddFileDependencies + the plain-CMake moc helper -------
# kdelibs' FindKQt4.cmake aliases qt4_automoc to KQT4_AUTOMOC, which calls
# MACRO_ADD_FILE_DEPENDENCIES.  That helper is a kdelibs *build* module
# (MacroAddFileDependencies.cmake) that kdelibs does not install into
# /opt/kuaternity/share/apps/cmake/modules, so a plain CMake project like
# poppler has to ship its own copy.
(ROOT / "cmake/modules/MacroAddFileDependencies.cmake").write_text(
    "# MacroAddFileDependencies.cmake -- supplied by Kuaternity (the kdelibs\n"
    "# original is a build-only module and is not installed with the Kcmake\n"
    "# modules that FindKQt4.cmake ships).  Used by KQT4_AUTOMOC.\n"
    "macro(MACRO_ADD_FILE_DEPENDENCIES _file)\n"
    "   get_source_file_property(_deps ${_file} OBJECT_DEPENDS)\n"
    "   if(_deps)\n"
    "      list(APPEND _deps ${ARGN})\n"
    "   else(_deps)\n"
    "      set(_deps ${ARGN})\n"
    "   endif(_deps)\n"
    "   set_source_files_properties(${_file} PROPERTIES OBJECT_DEPENDS \"${_deps}\")\n"
    "endmacro(MACRO_ADD_FILE_DEPENDENCIES)\n",
    encoding="utf-8")

edit("CMakeLists.txt", "include(MacroBoolTo01)\n",
     "include(MacroBoolTo01)\ninclude(MacroAddFileDependencies)\n")

# ---- .moc -> .kmoc (tree-wide fork convention) ---------------------------
# rename_kqt.py rewrites `#include <foo.moc>` to `.kmoc`, and kdelibs'
# KQT4_AUTOMOC (which the qt4_automoc alias maps to) only understands the
# `.kmoc` spelling, so this lone un-renamed `.moc` include never gets its
# moc file generated.
edit("qt4/src/poppler-optcontent.cc",
     '#include "poppler-optcontent.moc"\n',
     '#include "poppler-optcontent.kmoc"\n')

# The top-level options for the test programs are not needed either, but the
# option() calls stay (they are harmless and keep the file closer to upstream).

print("poppler 0.59.0 scratch modifications applied")