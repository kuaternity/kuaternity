#!/usr/bin/env python3
"""Apply the Kuaternity rebrand edits to a scratch copy of the BASE tree and
emit packages/kde-workspace/patches/rebrand-kuaternity.patch with correct
unified-diff hunk counts."""
from pathlib import Path
import difflib
import shutil

BASE = Path("/tmp/kws-renamed/kde-workspace-4.11.22")
WORK = Path("/tmp/kws-rebrand/kde-workspace-4.11.22")
OUT = Path("/workspace/packages/kde-workspace/patches/rebrand-kuaternity.patch")


def edit(rel, old, new):
    p = WORK / rel
    s = p.read_text()
    n = s.count(old)
    assert n == 1, f"{rel}: {old[:60]!r} found {n}"
    p.write_text(s.replace(old, new))


if WORK.parent.exists():
    shutil.rmtree(WORK.parent)
WORK.parent.mkdir(parents=True)
shutil.copytree(BASE, WORK, symlinks=True)


def _read(path: Path):
    if path.is_symlink():
        return os.readlink(path).encode()
    return path.read_bytes()


import os

# 1. Kuaternity X11 session entry
(WORK / "kuaternity.desktop").write_text(
    "[Desktop Entry]\n"
    "Type=XSession\n"
    "Name=Kuaternity Desktop Environment\n"
    "GenericName=Desktop Environment\n"
    "Comment=Kuaternity (KDE 4 fork) on a modern X11 stack\n"
    "TryExec=/opt/kuaternity/bin/startkde\n"
    "Exec=/opt/kuaternity/bin/startkde\n"
    "DesktopNames=KDE;Kuaternity;X-KDE;\n"
    "X-KDE-PluginName=kuaternity\n"
    "Encoding=UTF-8\n")

# 2. install it
edit("CMakeLists.txt",
     "if(NOT WIN32)\n"
     "  install(PROGRAMS ${CMAKE_CURRENT_BINARY_DIR}/startkde DESTINATION ${BIN_INSTALL_DIR})\n"
     "endif(NOT WIN32)\n",
     "if(NOT WIN32)\n"
     "  install(PROGRAMS ${CMAKE_CURRENT_BINARY_DIR}/startkde DESTINATION ${BIN_INSTALL_DIR})\n"
     "  # Kuaternity X11 session entry (display-manager agnostic: Xephyr, XDM, xinit).\n"
     "  # DESTINATION is relative to CMAKE_INSTALL_PREFIX, i.e. /opt/kuaternity/share/xsessions.\n"
     "  install(FILES kuaternity.desktop DESTINATION share/xsessions)\n"
     "endif(NOT WIN32)\n")

# 3. ksmserver about data
# Kuaternity is a solo, non-profit project that does not accept donations, and
# a user who wants to contribute or donate is pointed at KDE instead.  The
# statement lives in the KAboutData shortDescription (the About dialog slot),
# not in the --help description string, which stays upstream text.
edit("ksmserver/main.cpp",
     'static const char description[] = I18N_NOOP( "The reliable KDE session manager that talks the standard X11R6 \\nsession management protocol (XSMP)." );\n',
     'static const char description[] = I18N_NOOP( "The reliable KDE session manager that talks the standard X11R6 \\nsession management protocol (XSMP)." );\n'
     '// Kuaternity: about-dialog shortDescription (see the copy policy: solo,\n'
     '// non-profit, no donations, help KDE instead).\n'
     'static const char kuaternityAbout[] = I18N_NOOP( "Kuaternity is a solo, non-profit project and does not accept donations. If you would like to support open-source desktop software, please join and help KDE instead." );\n')
edit("ksmserver/main.cpp",
     'ki18n("The KDE Session Manager"),\n'
     "       version, ki18n(description), KAboutData::License_BSD,\n"
     '       ki18n("(C) 2000, The KDE Developers"));',
     'ki18n("The Kuaternity Session Manager"),\n'
     "       version, ki18n(kuaternityAbout), KAboutData::License_BSD,\n"
     '       ki18n("(C) 2000, The Kuaternity Developers"));')

# 4. kinfocenter about data (same statement in the shortDescription slot)
edit("kinfocenter/main.cpp",
     'KAboutData aboutKInfoCenter( "kinfocenter", 0, ki18n("KDE Info Center"),\n'
     "\t\tWORKSPACE_VERSION_STRING, ki18n(\"The KDE Info Center\"), KAboutData::License_GPL,\n"
     '\t\tki18n("(c) 2009-2010, The KDE SC KInfocenter Development Team"));',
     'KAboutData aboutKInfoCenter( "kinfocenter", 0, ki18n("Kuaternity Info Center"),\n'
     '\t\t"1.0", ki18n("Kuaternity is a solo, non-profit project and does not accept donations. If you would like to support open-source desktop software, please join and help KDE instead."), KAboutData::License_GPL,\n'
     '\t\tki18n("(c) 2009-2010, The Kuaternity Developers"));')

# 5. splash screen KCM labels
edit("ksplash/kcm/ksplashthememgr.desktop", "Name=Splash Screen",
     "Name=Kuaternity Splash Screen")
edit("ksplash/kcm/ksplashthememgr.desktop",
     "Comment=Manager for Splash Screen Themes",
     "Comment=Manager for Kuaternity Splash Screen Themes")

changed = []
for p in sorted(WORK.rglob("*")):
    if p.is_symlink():
        rel = str(p.relative_to(WORK))
        other = BASE / rel
        if other.is_symlink() and os.readlink(other) == os.readlink(p):
            continue
        if not other.is_symlink():
            changed.append(rel)
        continue
    if not p.is_file():
        continue
    rel = str(p.relative_to(WORK))
    other = BASE / rel
    if not other.is_file() or _read(other) != _read(p):
        changed.append(rel)

chunks = []
for rel in ["kuaternity.desktop"] + [c for c in changed if c != "kuaternity.desktop"]:
    a = (BASE / rel).read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True) if (BASE / rel).exists() else []
    b = (WORK / rel).read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
    chunks.extend(difflib.unified_diff(
        a, b, fromfile="a/" + rel, tofile="b/" + rel, lineterm="\n"))

OUT.write_text("".join(chunks), encoding="utf-8", errors="surrogateescape")
print(f"rebrand patch: {len(chunks)} lines for {len(changed)} files")
print("".join(chunks))