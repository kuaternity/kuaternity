#!/usr/bin/env python3
"""Deterministic scratch-tree modifications for polkit-kde-agent-1 0.99.0.

Run INSIDE the kuaternity-dev container.  Baseline is a pristine tarball
extract + scripts/rename_kqt.py (which renames Qt4 -> KQt4 in CMake and C++);
this script adds only the Kuaternity compatibility changes that become
packages/polkit-kde-agent-1/patches/*.patch.
"""
from pathlib import Path
import re

ROOT = Path("/tmp/polkit-kde-agent-1-work/polkit-kde-agent-1-v0.99.0")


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


# ---- CMake 4.x minimum-version hygiene ------------------------------------
for p in sorted(ROOT.rglob("CMakeLists.txt")) + sorted(ROOT.rglob("*.cmake")):
    rewrite(str(p.relative_to(ROOT)),
            lambda s: re.sub(r"cmake_minimum_required\s*\(\s*VERSION\s+(?:2\.[0-9]+(?:\.[0-9]+)?)(?:\s+FATAL_ERROR)?\s*\)",
                             "cmake_minimum_required(VERSION 3.10)", s))
# polkit-kde-agent-1's top-level CMakeLists.txt has no cmake_minimum_required at all;
# CMake 4 rejects it.  Add one.
_toplevel = ROOT / "CMakeLists.txt"
if "cmake_minimum_required" not in _toplevel.read_text():
    _toplevel.write_text("cmake_minimum_required(VERSION 3.10)\n\n" + _toplevel.read_text())
    print("  added cmake_minimum_required(VERSION 3.10) to CMakeLists.txt")

# ---- rename collateral: QUIET -> KQUIET in FindPolkitQt-1.cmake ------------
# rename_kqt.py rewrote "QUIET" to "KQUIET" inside the tree's own
# cmake/modules/FindPolkitQt-1.cmake.  find_package(... CONFIG KQUIET) then dies
# with "invalid argument KQUIET".  Restore QUIET.
for _p in sorted(ROOT.rglob("FindPolkitQt-1.cmake")):
    _t = _p.read_text()
    if "KQUIET" in _t:
        _p.write_text(_t.replace("KQUIET", "QUIET"))
        print("  restored QUIET in %s" % _p.relative_to(ROOT))

# ---- ${KDE4_KDEUI_LIBS} -> absolute path + add KQt libs --------------------
# CMake's built-in FindKDE4.cmake sets KDE4_KDEUI_LIBS to "KDE4__kdeui"
# (an imported-target reference that does not exist because no
# KDE4Config.cmake is installed).  Replace it with the actual library path,
# and add the KQt shared libraries that polkit-kde-agent-1 needs directly
# (they are only indirect dependencies otherwise, and --as-needed drops them).
edit("CMakeLists.txt",
     "target_link_libraries(polkit-kde-authentication-agent-1\n"
     "                                         ${KDE4_KDEUI_LIBS}\n"
     "                                         ${POLKITQT-1_LIBRARIES}\n"
     ")\n",
     "target_link_libraries(polkit-kde-authentication-agent-1\n"
     "                                         /opt/kuaternity/lib/libkdeui.so\n"
     "                                         /opt/kuaternity/lib/libkdecore.so\n"
     "                                         /opt/kuaternity/lib/libKQtGui.so\n"
     "                                         /opt/kuaternity/lib/libKQtCore.so\n"
     "                                         /opt/kuaternity/lib/libKQtDBus.so\n"
     "                                         ${POLKITQT-1_LIBRARIES}\n"
     ")\n")

# ---- autostart discovery: real entry in the session's XDG autostart dir ----
# kdelibs' klauncher (kinit/autostart.cpp) enumerates
#   KStandardDirs::findAllResources("autostart", "*.desktop", NoDuplicates)
# Resource type "autostart" is built from %xdgconf-autostart// (i.e.
# $XDG_CONFIG_DIRS/autostart, searched first) followed by share/autostart
# under every KDE prefix.  NoDuplicates dedupes by *basename*, so a host
# Plasma 6 file of the same name in /etc/xdg/autostart shadows our
# share/autostart copy - which is exactly what kde-workspace's
# polkit-kde-authentication-agent-1.desktop Hidden shim does on purpose.
#
# Install a second, real entry with a distinct basename into
# $XDG_CONFIG_DIRS/autostart (startkde puts /opt/kuaternity/etc/xdg first).
# It is not shadowed by the hidden shim, so klauncher launches the Kuaternity
# agent on every fresh login, while the shim keeps the host Qt6 agent out.
edit("CMakeLists.txt",
     "configure_file(polkit-kde-authentication-agent-1.desktop.in ${CMAKE_BINARY_DIR}/polkit-kde-authentication-agent-1.desktop)\n",
     "configure_file(polkit-kde-authentication-agent-1.desktop.in ${CMAKE_BINARY_DIR}/polkit-kde-authentication-agent-1.desktop)\n"
     "\n"
     "# Kuaternity: klauncher's autostart resource scans $XDG_CONFIG_DIRS/autostart\n"
     "# *before* $KDEDIRS/share/autostart and dedupes by basename, so the\n"
     "# kde-workspace Hidden shim named polkit-kde-authentication-agent-1.desktop\n"
     "# (which hides the host Plasma 6 agent) also hides our share/autostart copy.\n"
     "# A distinct basename in the XDG autostart directory is enumerated and\n"
     "# launches the Kuaternity agent on a fresh KDE login.\n"
     "configure_file(polkit-kde-authentication-agent-1.desktop.in ${CMAKE_BINARY_DIR}/kuaternity-polkit-kde-authentication-agent-1.desktop)\n")

edit("CMakeLists.txt",
     "install(FILES ${CMAKE_BINARY_DIR}/polkit-kde-authentication-agent-1.desktop DESTINATION ${KDE4_AUTOSTART_INSTALL_DIR})\n",
     "install(FILES ${CMAKE_BINARY_DIR}/polkit-kde-authentication-agent-1.desktop DESTINATION ${KDE4_AUTOSTART_INSTALL_DIR})\n"
     "install(FILES ${CMAKE_BINARY_DIR}/kuaternity-polkit-kde-authentication-agent-1.desktop DESTINATION ${SYSCONF_INSTALL_DIR}/xdg/autostart)\n")

# ---- center the authentication dialog on the active screen -----------------
# The dialog is created without a parent and was left at its default position;
# centre it explicitly (KWin, which supports full placement, keeps doing its
# own placement; the fallback path and plain X11 sessions get a centred,
# active-screen dialog).
edit("AuthDialog.cpp",
     "    } else {\n"
     "        userCB->addItem(\"\", KQVariant(identities[0].toString()));\n"
     "        userCB->setCurrentIndex(0);\n"
     "    }\n"
     "}\n",
     "    } else {\n"
     "        userCB->addItem(\"\", KQVariant(identities[0].toString()));\n"
     "        userCB->setCurrentIndex(0);\n"
     "    }\n"
     "\n"
     "    // Center on the active screen (no-op when the window manager handles\n"
     "    // full placement, which KWin does).\n"
     "    KDialog::centerOnScreen(this);\n"
     "}\n")

print("polkit-kde-agent-1 scratch modifications applied")
