#!/usr/bin/env python3
"""Generate configure patch adding KQt compatibility aliases for untouched 3rdparty code."""
from pathlib import Path

SRC = Path("/workspace/packages/kqt/src/qt-everywhere-opensource-src-4.8.7/configure")
OUT = Path("/workspace/packages/kqt/patches/0030-configure-3rdparty-type-aliases.patch")

ALIASES = [
    ("QString", "KQString"),
    ("QStringList", "KQStringList"),
    ("QLatin1String", "KQLatin1String"),
    ("QLatin1Char", "KQLatin1Char"),
    ("QByteArray", "KQByteArray"),
    ("QVector", "KQVector"),
    ("QDir", "KQDir"),
    ("QFile", "KQFile"),
    ("QFileInfo", "KQFileInfo"),
    ("QIODevice", "KQIODevice"),
    ("QDateTime", "KQDateTime"),
    ("QTime", "KQTime"),
    ("QCryptographicHash", "KQCryptographicHash"),
]

s = SRC.read_text()
old = "#ifndef qTan\n#define qTan kqTan\n#endif\n#endif\nEOF\n"
assert s.count(old) == 1, s.count(old)
alias_lines = "".join(
    f"#ifndef {old_name}\n#define {old_name} {new_name}\n#endif\n"
    for old_name, new_name in ALIASES
)
namespace_alias = """namespace KQt {}
namespace Qt = KQt;
"""
new = (
    "#ifndef qTan\n#define qTan kqTan\n#endif\n"
    + alias_lines
    + namespace_alias
    + "#endif\nEOF\n"
)
b = s.replace(old, new)

import difflib

diff = difflib.unified_diff(
    s.splitlines(keepends=True),
    b.splitlines(keepends=True),
    fromfile="a/configure",
    tofile="b/configure",
    n=3,
)
OUT.write_text("".join(diff))
print(f"wrote {OUT}")
