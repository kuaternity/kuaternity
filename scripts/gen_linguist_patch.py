#!/usr/bin/env python3
"""Generate lupdate/messagemodel patch for renamed tokens and GCC 16 pointer checks."""
from pathlib import Path
import difflib

ROOT = Path("/workspace/packages/kqt/src/qt-everywhere-opensource-src-4.8.7")
OUT = Path("/workspace/packages/kqt/patches/0031-linguist-renamed-token-matching.patch")

cpp = ROOT / "tools/linguist/lupdate/cpp.cpp"
s = cpp.read_text()
replacements = {
    "case 'Q':": "case 'K':",
    "case 'q':": "case 'k':",
    "strQ_OBJECT": "strKQ_OBJECT",
    "strQ_DECLARE_TR_FUNCTIONS": "strKQ_DECLARE_TR_FUNCTIONS",
    "strQT_TR_NOOP": "strKQT_TR_NOOP",
    "strQT_TRID_NOOP": "strKQT_TRID_NOOP",
    "strQT_TRANSLATE_NOOP3_UTF8": "strKQT_TRANSLATE_NOOP3_UTF8",
    "strQT_TRANSLATE_NOOP_UTF8": "strKQT_TRANSLATE_NOOP_UTF8",
    "strQT_TRANSLATE_NOOP3": "strKQT_TRANSLATE_NOOP3",
    "strQT_TRANSLATE_NOOP": "strKQT_TRANSLATE_NOOP",
    "strQT_TR_NOOP_UTF8": "strKQT_TR_NOOP_UTF8",
    "strQApplication": "strKQApplication",
    "strQCoreApplication": "strKQCoreApplication",
    "strqtTrId": "strkqtTrId",
}
# Longest first so QT_TRANSLATE_NOOP3_UTF8 is not partially replaced.
for old in sorted(replacements, key=len, reverse=True):
    s = s.replace(old, replacements[old])
b = s

mm = ROOT / "tools/linguist/linguist/messagemodel.cpp"
t = mm.read_text()
old_checks = [
    "if (c->findMessage(m->text(), m->comment()) >= 0)",
    "if (mc->findMessage(m->text(), m->comment()) >= 0)",
]
assert all(t.count(check) == 1 for check in old_checks), [t.count(c) for c in old_checks]
u = t
for check in old_checks:
    u = u.replace(check, check.replace(" >= 0", " != 0"))

parts = []
parts.extend(difflib.unified_diff(
    cpp.read_text().splitlines(keepends=True),
    b.splitlines(keepends=True),
    fromfile="a/tools/linguist/lupdate/cpp.cpp",
    tofile="b/tools/linguist/lupdate/cpp.cpp",
    n=3,
    lineterm="\n",
))
parts.extend(difflib.unified_diff(
    mm.read_text().splitlines(keepends=True),
    u.splitlines(keepends=True),
    fromfile="a/tools/linguist/linguist/messagemodel.cpp",
    tofile="b/tools/linguist/linguist/messagemodel.cpp",
    n=3,
    lineterm="\n",
))
OUT.write_text("".join(parts))
print(f"wrote {OUT}")
