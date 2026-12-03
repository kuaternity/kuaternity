#!/usr/bin/env python3
"""Regenerate kqt patches 0033 (JavaScriptCore Qt4 adaptation) and 0034
(extended 3rdparty type/macro aliases in configure) from the live source tree."""
from pathlib import Path
import difflib

BASE = Path("/tmp/kqt-base")
TREE = Path("/workspace/packages/kqt/src/qt-everywhere-opensource-src-4.8.7")
OUT = Path("/workspace/packages/kqt/patches")

P0033 = [
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/Vector.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/unicode/qt4/UnicodeQt4.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/qt/ThreadingQt.cpp",
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/ThreadSpecific.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/jsc.cpp",
    "src/3rdparty/javascriptcore/JavaScriptCore/runtime/UString.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/qt/MainThreadQt.cpp",
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/Platform.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/TypeTraits.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/wtf/HashTable.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/runtime/Structure.h",
    "src/3rdparty/javascriptcore/JavaScriptCore/runtime/Structure.cpp",
    "src/3rdparty/javascriptcore/JavaScriptCore/interpreter/Interpreter.cpp",
    "src/3rdparty/javascriptcore/JavaScriptCore/jit/JITStubs.cpp",
]
P0034 = ["configure"]


def diff(rel):
    a = (BASE / rel).read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
    b = (TREE / rel).read_text(encoding="utf-8", errors="surrogateescape").splitlines(keepends=True)
    return list(difflib.unified_diff(a, b, fromfile="a/" + rel, tofile="b/" + rel))


for name, files in [("0033-jscore-bare-qt-includes.patch", P0033),
                    ("0034-3rdparty-extended-aliases.patch", P0034)]:
    chunks = []
    for rel in files:
        chunks.extend(diff(rel))
    (OUT / name).write_text("".join(chunks), encoding="utf-8", errors="surrogateescape")
    print(f"{name}: {len(chunks)} lines")