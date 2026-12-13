#!/usr/bin/env python3
"""Generate canonical patch files from the prepared scratch tree (inside container)."""
from pathlib import Path
import difflib
import re

BASE = Path("/tmp/kdelibs-renamed/kdelibs-4.14.38")
WORK = Path("/tmp/kdelibs-work/kdelibs-4.14.38")
OUT = Path("/workspace/packages/kdelibs/patches")

TEST_GUARD_FILES = sorted(
    str(p.relative_to(BASE)) for p in BASE.rglob("CMakeLists.txt")
    if re.search(r"^\s*add_subdirectory\s*\(\s*[^)]*test[^)]*\s*\)\s*$",
                 p.read_text(), re.I | re.M)
)

BASE_0001 = [
    "CMakeLists.txt",
    "cmake/modules-tests/TestFindPackage.cmake",
    "kdeui/tests/bihash/CMakeLists.txt",
    "kjsembed/qtonly/FindQJSInternal.cmake",
    "knewstuff/CMakeLists.txt",
    "kio/misc/kpac/CMakeLists.txt",
    "kdeui/tests/CMakeLists.txt",
]

GROUPS = [
    ("0001-cmake4-and-optional-deps.patch",
     BASE_0001 + [f for f in TEST_GUARD_FILES if f not in BASE_0001]),
    ("0002-add-findkqt4-module.patch", [
        "cmake/modules/FindKQt4.cmake",
        "cmake/modules/CMakeLists.txt",
    ]),
    ("0003-restore-quiet-keyword.patch", sorted(
        str(p.relative_to(BASE)) for p in BASE.glob("cmake/modules/*.cmake")
        if p.name not in ("FindKDE4Internal.cmake", "FindKQt4.cmake", "KDE4Macros.cmake")
        and (WORK / p.relative_to(BASE)).exists()
        and p.read_bytes() != (WORK / p.relative_to(BASE)).read_bytes()
    )),
    ("0004-findkde4internal-kqt4.patch", [
        "cmake/modules/FindKDE4Internal.cmake",
    ]),
    ("0005-modern-link-and-automoc.patch", [
        "cmake/modules/KDE4Macros.cmake",
        "kdeui/tests/proxymodeltestsuite/CMakeLists.txt",
    ]),
    ("0006-dbusmenuqt-optional.patch", [
        "kdeui/notifications/kstatusnotifieritem.cpp",
    ]),
    ("0007-repair-root-includes.patch", sorted(
        str(p.relative_to(BASE)) for p in BASE.rglob("*")
        if p.suffix in (".h", ".cpp")
        and re.search(
            r"#include <(?:KQtCore|KQtGui|KQtDBus|KQtTest|KQtDebug|"
            r"KQtAlgorithms|KQtGlobal|KQtEndian|KQtConcurrentRun)>",
            p.read_text(encoding="utf-8", errors="surrogateescape"),
        )
    )),
    ("0008-gcc16-and-portability.patch", [
        "kdecore/localization/klocale_kde.cpp",
        "kio/kfile/kpropertiesdialog.cpp",
        "kio/kssl/ksslutils.cpp",
        "kio/kssl/ksslcertificate.cpp",
        "kio/kssl/kopenssl.cpp",
        "kjsembed/kjsembed/KQBrush_bind.cpp",
        "kjsembed/kjsembed/test/KQByteArray_bind.cpp",
        "kimgio/CMakeLists.txt",
        "kimgio/jp2.cpp",
        "kio/bookmarks/kbookmarkimporter.cc",
        "kio/kfile/kopenwithdialog.cpp",
        "kdeui/kernel/kglobalsettings.cpp",
        "kinit/klauncher.cpp",
        "dnssd/servicemodel.cpp",
        "kdecore/kconfig_compiler/kconfig_compiler.cpp",
        "kdeui/widgets/kmainwindow.cpp",
    ]),
    ("0009-dbus-annotations.patch", sorted(
        str(p.relative_to(BASE)) for p in BASE.rglob("*.xml")
        if (WORK / p.relative_to(BASE)).exists()
        and p.read_bytes() != (WORK / p.relative_to(BASE)).read_bytes()
    )),
    ("rebrand-kuaternity.patch", [
        "kdeui/dialogs/kaboutkdedialog_p.cpp",
    ]),
    ("0010-restore-dom-exception-names.patch", [
        "khtml/dom/dom_exception.h",
        "khtml/dom/dom_node.cpp",
    ]),
    ("0011-plasma-and-kross-enablement.patch", [
        "kross/kjs/CMakeLists.txt",
        "kross/qts/values_p.h",
        "kio/misc/kpac/discovery.cpp",
        "plasma/applet.cpp",
        "kross/modules/form.cpp",
    ]),
]


def diff_file(rel):
    a = BASE / rel
    b = WORK / rel
    if a.exists():
        old = a.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
    else:
        old = []
    if b.exists():
        new = b.read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
    else:
        new = []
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
    if not chunks:
        # An empty group is legitimate: the phase-11 rename_kqt.py annotation
        # fix, for example, removed the need for the 0009 dbus-annotation
        # repair entirely.  Write no file and make sure no stale one survives,
        # so `patch -p1 --forward -i` never sees a zero-byte patch.
        stale = OUT / name
        if stale.exists():
            stale.unlink()
            print(f"{name}: empty (stale file removed)")
        else:
            print(f"{name}: empty (nothing to patch)")
        continue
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
