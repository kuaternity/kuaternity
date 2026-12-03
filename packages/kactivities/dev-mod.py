#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for the kactivities Phase 3B build.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball extract
+ scripts/rename_kqt.py; this script adds only the Kuaternity compatibility
changes that become packages/kactivities/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/kact-work/kactivities-4.13.3")


def edit(rel, old, new, count=1):
    p = ROOT / rel
    s = p.read_text()
    n = s.count(old)
    if n < count:
        raise SystemExit(f"MISSING in {rel}: {old[:90]!r} (found {n}, want {count})")
    p.write_text(s.replace(old, new, count if count else -1))


# ---- 0001: CMake 4.x minimum-version hygiene --------------------------------
# The top-level CMakeLists.txt starts with project(); CMake 4.5 requires
# cmake_minimum_required() to be called first.
p = ROOT / "CMakeLists.txt"
s = p.read_text()
if "cmake_minimum_required" not in s:
    p.write_text("cmake_minimum_required(VERSION 3.10)\n\n" + s)

# Any bundled *.cmake / test CMakeLists with an ancient minimum version.
for q in list(ROOT.rglob("CMakeLists.txt")) + list(ROOT.rglob("*.cmake")):
    s = q.read_text()
    s2 = re.sub(r"cmake_minimum_required\(VERSION (?:2\.[0-9]+(?:\.[0-9]+)?)(?: FATAL_ERROR)?\)",
                "cmake_minimum_required(VERSION 3.10)", s)
    if s2 != s:
        q.write_text(s2)

# ---- 0003: restore QUIET keyword collateral from rename_kqt.py -------------
for q in list(ROOT.rglob("*.cmake")) + list(ROOT.rglob("CMakeLists.txt")):
    s = q.read_text()
    s2 = re.sub(r"\bKQUIETLY\b", "QUIETLY", s)
    s2 = re.sub(r"\bKQUIET\b", "QUIET", s2)
    if s2 != s:
        q.write_text(s2)

# ---- 0007-equivalent: repair root-level forwarding includes ------------------
# The deterministic rename turns <QtFoo> into <KQtFoo>, but only real module
# directories are installed under /opt/kuaternity/include.  Map the module
# shims to the concrete headers that exist in the isolated Kqt install.
include_map = {
    "KQtCore": "KQtCore/KQtCore",
    "KQtGui": "KQtGui/KQtGui",
    "KQtDBus": "KQtDBus/KQtDBus",
    "KQtTest": "KQtTest/KQtTest",
    "KQtDebug": "KQtCore/qdebug.h",
    "KQtAlgorithms": "KQtCore/qalgorithms.h",
    "KQtGlobal": "KQtCore/qglobal.h",
    "KQtEndian": "KQtCore/qendian.h",
    "KQtConcurrentRun": "KQtCore/KQtConcurrentRun",
    "KQMatrix": "KQtGui/qmatrix.h",
}
for q in ROOT.rglob("*"):
    if q.suffix not in (".h", ".cpp"):
        continue
    s = q.read_text(encoding="utf-8", errors="surrogateescape")
    out = s
    for old, new in include_map.items():
        out = out.replace(f"#include <{old}>", f"#include <{new}>")
    if out != s:
        q.write_text(out, encoding="utf-8", errors="surrogateescape")

# ---- optional KDeclarative ---------------------------------------------------
# Kqt gutted KQtDeclarative, and kdelibs therefore skipped libkdeclarative.  The
# workspace settings KCM needs it; the settings subdirectory is already guarded
# by if(KDeclarative_FOUND), so only the macro_log_feature() REQUIRED flag has
# to become OPTIONAL for the configure to proceed.
# (the deterministic rename rewrites the "(QML)" wording inside the message
#  string to "(KQML)", so match the post-rename spelling)
edit("src/workspace/CMakeLists.txt",
     '    KDeclarative_FOUND "libkdeclarative" "KDE Declarative (KQML) support from kdelibs is needed for the settings module" "http://www.kde.org"\n'
     '    TRUE "" ""',
     '    KDeclarative_FOUND "libkdeclarative" "KDE Declarative (KQML) support from kdelibs is needed for the settings module" "http://www.kde.org"\n'
     '    FALSE "" ""')

# ---- plugin ABI: export Plugin from kactivitymanagerd -----------------------
# Every activity plugin derives from Plugin, whose Q_OBJECT metaobject is
# compiled into the executable.  The plugin DSOs carry their own hidden copy of
# Plugin::staticMetaObject; without -rdynamic, qobject_cast<Plugin *>() fails,
# KPluginFactory::create() deletes the otherwise-valid plugin, and
# ActivityRankingPlugin's destructor later dereferences the half-initialized
# private pointer during Application::loadPlugins().  ENABLE_EXPORTS puts the
# executable's Plugin symbols in the dynamic symbol table so the DSOs interpose
# on the same metaobject, exactly like the KDE4 executables this code came from.
edit("src/service/CMakeLists.txt",
     "set_target_properties (activity-manager\n"
     "    PROPERTIES OUTPUT_NAME kactivitymanagerd\n"
     "    )\n",
     "set_target_properties (activity-manager\n"
     "    PROPERTIES OUTPUT_NAME kactivitymanagerd\n"
     "    )\n"
     "\n"
     "# Kuaternity: export Plugin's metaobject for KPluginFactory::create<Plugin>().\n"
     "set_target_properties (activity-manager PROPERTIES ENABLE_EXPORTS TRUE)\n")

print("kactivities scratch modifications applied")