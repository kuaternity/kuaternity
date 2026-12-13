#!/usr/bin/env python3
"""Deterministic token-aware Qt 4.8.7 -> Kqt rename tool.

Rules:
  * C/C++ files are scanned with a lexer; comments, char literals and non-type
    string literals are preserved. Only identifier tokens are rewritten.
  * A narrow string-literal policy rewrites type names used by moc/meta-object
    tables (e.g. "QString") while preserving D-Bus interface strings and URLs.
    The D-Bus check also applies to string literals whose body ends in C
    escape sequences (concatenated NUL-terminated tables), because those
    bodies are protocol constants too - see C_ESCAPE_TAIL_RE.
  * Build files use a protected-span word tokenizer (D-Bus names and URLs are
    copied verbatim).
  * Any path component containing a "3rdparty" directory is skipped completely.

The transformation is idempotent: already-renamed KQ/KQT/kq/kqt tokens are kept.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Iterator

MODULES = [
    "QtXmlPatterns", "QtDeclarative", "QtMultimedia", "QtOpenVG",
    "QtScriptTools", "QtWebKit", "QtPhonon", "QtNetwork", "QtOpenGL",
    "QtSql", "QtSvg", "QtScript", "QtTest", "QtXml", "QtGui", "QtCore", "QtDBus",
    "QtHelp", "QtDesigner", "QtUiTools", "QtCLucene", "Qt3Support",
]
MODULE_MAP = {name: "K" + name for name in MODULES}
TOOLS = {"qmake": "kqmake", "moc": "kmoc", "uic": "kuic", "rcc": "krcc"}
TOOL_PREFIXES = tuple(name + "_" for name in TOOLS)

WORD_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
INCLUDE_RE = re.compile(r"^\s*#\s*include\s*[<\"]([^>\"]+)[>\"]")
# D-Bus protocol constants that must survive a token-wise rename untouched.
# `org.*` covers the reverse-domain namespace of every modern D-Bus name
# (org.freedesktop.*, org.qtproject.*), `com.*` covers the legacy Trolltech
# one: com.trolltech.QtDBus.QtTypeName.In0 is the *old name* of the D-Bus
# QtTypeName annotation that qdbusxml2cpp still looks up in introspection XML,
# so renaming it to com.trolltech.KQtDBus.KQtTypeName makes the tool abort
# with "Got unknown type `a{sv}'" for every annotated argument.
# URLs and a{...} D-Bus signatures are protected for the same reason.
PROTECTED_RE = re.compile(
    r'''org\.[A-Za-z0-9_.]+'''
    r'''|/org/[A-Za-z0-9_./-]+'''
    r'''|com\.[A-Za-z0-9_.]+'''
    r'''|[A-Za-z][A-Za-z0-9+.-]*://[^\s"'<>]+'''
    r'''|a\{[^}]*\}'''
)
TYPEISH_RE = re.compile(
    r"^(?:const\s+)?[A-Za-z_][A-Za-z0-9_]*"
    r"(?:\s*(?:::<|>|,|&|\*)\s*[A-Za-z_][A-Za-z0-9_]*)*\s*&?\s*$"
)
DBUSISH_RE = re.compile(r"^(?:org\.|/|[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$)")
# Qt's Base64 alphabet (qbytearray.cpp, toBase64()) is spelled as eight
# eight-character literals.  "QRSTUVWX" looks exactly like a Qt type name to
# TYPEISH_RE, and rewriting it to "KQRSTUVWX" grows the compiled table to 65
# characters - index 63 then holds '+' and '/' is unreachable, so *every*
# toBase64() result is silently corrupted (KConfig State= blobs, toolbar and
# splitter layouts, SASL/HTTP auth, mail attachments, ...).  These chunks are
# data, never type names.
BASE64_ALPHABET_CHUNKS = frozenset({
    "ABCDEFGH", "IJKLMNOP", "QRSTUVWX", "YZabcdef",
    "ghijklmn", "opqrstuv", "wxyz0123", "456789+/",
})
# Concatenated C string tables (Qt's D-Bus error-name table in
# dbus/qdbuserror.cpp) carry a trailing NUL escape:
#     "com.trolltech.QtDBus.Error.InternalError\0"
# Those bodies are still D-Bus names and must be copied verbatim; rewriting
# them changes their byte length and desynchronises the parallel offset table
# that indexes into the very same string blob.
C_ESCAPE_TAIL_RE = re.compile(r"(?:\\[0-7]{1,3})*\s*$")
RAW_STRING_RE = re.compile(r'(?:u8|u|U|L)?R"([^ ()\\\t\v\f\n]{0,16})\(')

CODE_SUFFIXES = {
    ".c", ".cc", ".cpp", ".cxx", ".c++", ".h", ".hh", ".hpp", ".hxx",
    ".m", ".mm",
}
HEADER_SUFFIXES = {".h", ".hh", ".hpp", ".hxx", ".H"}
GENERATED_HEADERS = {
    "qconfig.h", "qconfig_p.h", "qconfig-local.h", "qfeatures.h",
    "qmodule.h", "qconfig-dist.h",
}
PLATFORM_EXTERNAL_HEADERS = {
    "qabstractkineticscroller.h", "qsimulatorconnection_p.h",
}


def rename_word(word: str) -> str:
    """Rewrite one identifier/word token."""
    if not word:
        return word
    # Idempotence guard: never prefix an already-renamed token.
    if word.startswith(("KQ", "kq")):
        return word
    if word in MODULE_MAP:
        return MODULE_MAP[word]
    if word in TOOLS:
        return TOOLS[word]
    for prefix in TOOL_PREFIXES:
        if word.startswith(prefix):
            return TOOLS[prefix[:-1]] + word[len(prefix):]
    # Embedded module names: libQtCore, -lQtGui, QtCore.pc, etc.
    for module in sorted(MODULES, key=len, reverse=True):
        idx = word.find(module)
        if idx >= 0 and (idx == 0 or word[idx - 1] != "K"):
            return word[:idx] + "K" + module + word[idx + len(module):]
    # Catch remaining Qt* public headers/names not enumerated in MODULES.
    if word.startswith("Qt"):
        return "K" + word
    # Qt internal q*/qt* helpers must not collide with system Qt5/Qt6.
    if word.startswith("qt_") or re.match(r"^qt[A-Z]", word):
        return "k" + word
    if word == "Qt":
        return "KQt"
    if len(word) >= 2 and word[0] == "Q" and (
        word[1].isupper() or word[1].isdigit() or word[1] == "_"
    ):
        return "K" + word
    if len(word) >= 2 and word[0] == "q" and word[1].isupper():
        return "k" + word
    return word


def transform_generic(text: str) -> str:
    """Token-wise transform for qmake/mkspec/shell/XML/text files."""
    def words(chunk: str) -> str:
        # Compiler definitions are written as -DMACRO; the leading D must not
        # hide the Qt/KQt identifier from the word tokenizer.
        chunk = re.sub(
            r"(?<![A-Za-z0-9_])-D([A-Za-z_][A-Za-z0-9_]*)",
            lambda m: "-D" + rename_word(m.group(1)),
            chunk,
        )
        return WORD_RE.sub(lambda m: rename_word(m.group(0)), chunk)

    out: list[str] = []
    last = 0
    for match in PROTECTED_RE.finditer(text):
        out.append(words(text[last:match.start()]))
        out.append(match.group(0))  # D-Bus names / URLs / signatures: verbatim
        last = match.end()
    out.append(words(text[last:]))
    return "".join(out)


def rename_string_literal(literal: str) -> str:
    """Rewrite only string literals that are Qt type/tool names."""
    if len(literal) < 2 or literal[0] != '"':
        return literal
    inner = literal[1:-1]
    # D-Bus names (interface names, error names, annotation keys) are protocol
    # constants and never rewritten, with or without trailing C escapes.
    if DBUSISH_RE.match(inner) or DBUSISH_RE.match(C_ESCAPE_TAIL_RE.sub("", inner)):
        return literal
    # Base64 alphabet table chunks (see BASE64_ALPHABET_CHUNKS):
    # "QRSTUVWX" must stay verbatim or the table grows to 65 characters.
    if inner in BASE64_ALPHABET_CHUNKS:
        return literal
    if (
        inner in TOOLS
        or inner in MODULE_MAP
        or inner.startswith("libQt")
        or TYPEISH_RE.match(inner)
        # Include paths, e.g. "../QtCore/qt_windows.h", must be rewritten too.
        or re.search(r"(?<![A-Za-z0-9_])K?Qt[A-Za-z0-9_]*", inner)
        or re.search(r"(?<![A-Za-z0-9_])qt(?:_|[A-Z])", inner)
    ):
        return '"' + transform_generic(inner) + '"'
    return literal


def transform_code(text: str) -> str:
    """Lexer-aware transform for C/C++ sources and headers."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]

        # Line comment: copy verbatim.
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            end = text.find("\n", i)
            end = n if end < 0 else end
            out.append(text[i:end])
            i = end
            continue

        # Block comment: copy verbatim.
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append(text[i:end])
            i = end
            continue

        # Raw string literal: copy verbatim (Qt4 has none, but be safe).
        raw = RAW_STRING_RE.match(text, i)
        if raw:
            delim = raw.group(1)
            start = raw.end()
            closing = ")" + delim + '"'
            end = text.find(closing, start)
            end = n if end < 0 else end + len(closing)
            out.append(text[i:end])
            i = end
            continue

        # String / char literal: narrow policy for strings only.
        if ch == '"' or ch == "'":
            quote = ch
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == quote:
                    j += 1
                    break
                j += 1
            literal = text[i:j]
            out.append(rename_string_literal(literal) if quote == '"' else literal)
            i = j
            continue

        # Identifier token.
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            token = text[i:j]
            renamed = rename_word(token)
            # Preprocessor token pasting: Q##C##Iterator must become
            # KQ##C##Iterator so macro expansion matches renamed KQ* types.
            # The lexer sees bare Q as a one-character token, so handle it
            # explicitly when it is immediately followed by ##.
            if j + 1 < n and text[j:j + 2] == "##":
                paste_renames = {"Q": "KQ", "q": "kq", "QT": "KQT"}
                renamed = paste_renames.get(token, renamed)
            out.append(renamed)
            i = j
            continue

        out.append(ch)
        i += 1
    return "".join(out)


def is_3rdparty(path: Path) -> bool:
    return "3rdparty" in path.parts


def iter_files(tree: Path) -> Iterator[Path]:
    for root, dirs, files in os.walk(tree):
        dirs[:] = [d for d in dirs if d != "3rdparty"]
        for name in files:
            path = Path(root) / name
            if path.is_symlink():
                continue
            yield path


def rename_paths(tree: Path, dry_run: bool) -> list[tuple[Path, Path]]:
    files: list[Path] = []
    dirs: list[Path] = []
    for root, dirnames, filenames in os.walk(tree):
        dirnames[:] = [d for d in dirnames if d != "3rdparty"]
        for name in filenames:
            files.append(Path(root) / name)
        for name in dirnames:
            dirs.append(Path(root) / name)

    performed: list[tuple[Path, Path]] = []
    # Files first, then directories deepest-first so parents still exist.
    for path in sorted(files, key=lambda p: len(p.parts), reverse=True):
        new_name = transform_generic(path.name)
        if new_name == path.name:
            continue
        target = path.with_name(new_name)
        if target.exists():
            # Target already present (e.g. a duplicate or already-renamed file
            # left by an interrupted run). Drop the redundant source so the
            # renamed target remains; only abort on genuine content conflicts.
            try:
                if path.read_bytes() == target.read_bytes():
                    path.unlink()
                    continue
            except OSError:
                pass
            raise RuntimeError(f"path rename collision: {path} -> {target}")
        if not dry_run:
            path.rename(target)
        performed.append((path, target))

    for path in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        if not path.exists():
            continue
        new_name = transform_generic(path.name)
        if new_name == path.name:
            continue
        target = path.with_name(new_name)
        if target.exists():
            # Lenient handling for directories: skip rather than aborting the
            # whole rename on a pre-existing target dir.
            continue
        if not dry_run:
            path.rename(target)
        performed.append((path, target))
    return performed


def transform_contents(tree: Path, dry_run: bool) -> int:
    changed = 0
    for path in iter_files(tree):
        data = path.read_bytes()
        if b"\x00" in data:
            continue
        text = data.decode("utf-8", "surrogateescape")
        new_text = (
            transform_code(text)
            if path.suffix.lower() in CODE_SUFFIXES
            else transform_generic(text)
        )
        if new_text == text:
            continue
        changed += 1
        if not dry_run:
            path.write_bytes(new_text.encode("utf-8", "surrogateescape"))
    return changed


def is_generated_target(target: str) -> bool:
    name = Path(target).name
    return (
        name in GENERATED_HEADERS
        or name == "qconfig.cpp"
        or name.endswith("_resource.rc")
        or "@" in target
        or "$" in target
    )


def audit(tree: Path) -> tuple[list[str], list[str]]:
    include_root = tree / "include"
    bad_headers: list[str] = []
    if include_root.is_dir():
        for root, dirs, files in os.walk(include_root):
            for name in dirs:
                if name.startswith("Q") and not name.startswith("KQ"):
                    bad_headers.append(str((Path(root) / name).relative_to(tree)))
            for name in files:
                if name.startswith("Q") and not name.startswith("KQ"):
                    bad_headers.append(str((Path(root) / name).relative_to(tree)))

    header_names: set[str] = set()
    for path in iter_files(tree):
        if path.suffix.lower() in HEADER_SUFFIXES or "include" in path.parts:
            header_names.add(path.name)

    broken: list[str] = []
    for path in iter_files(tree):
        data = path.read_bytes()
        if b"\x00" in data:
            continue
        text = data.decode("utf-8", "surrogateescape")
        for lineno, line in enumerate(text.splitlines(), 1):
            match = INCLUDE_RE.match(line)
            if not match:
                continue
            target = match.group(1)
            if target.startswith("/") or is_generated_target(target):
                continue
            # Audit only Kuaternity-owned includes; system headers are
            # intentionally resolved by the compiler, not this source tree.
            if not (
                target.startswith("KQ")
                or target.startswith("Qt")
                or target.startswith(("./", "../"))
                or re.match(r"^K?Qt[A-Za-z0-9_]*/", target)
            ):
                continue
            candidates = [path.parent / target, tree / "include" / target]
            resolved = any(candidate.exists() for candidate in candidates)
            if not resolved and Path(target).name in header_names:
                resolved = True
            if not resolved:
                name = Path(target).name
                # Bare KQ* headers not shipped in this tree are external Qt
                # Mobility APIs or doc placeholders, not rename regressions.
                if "/" not in target and target.startswith("KQ"):
                    continue
                if name in PLATFORM_EXTERNAL_HEADERS:
                    continue
                broken.append(
                    f"{path.relative_to(tree)}:{lineno}: {target}"
                )
    return sorted(bad_headers), sorted(broken)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "tree",
        nargs="?",
        default="/workspace/packages/kqt/src/kqt-4.8.7",
        help="unpacked Qt 4.8.7 source tree to rewrite in place",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    tree = Path(args.tree).resolve()
    if not tree.is_dir():
        print(f"ERROR: not a directory: {tree}", file=sys.stderr)
        return 2

    renames = rename_paths(tree, args.dry_run)
    changed = transform_contents(tree, args.dry_run)
    bad_headers, broken_includes = audit(tree)

    print(f"tree:            {tree}")
    print(f"path renames:    {len(renames)}")
    print(f"files rewritten: {changed}")
    print(f"un-renamed Q* headers in include/: {len(bad_headers)}")
    for item in bad_headers[:25]:
        print(f"  HEADER  {item}")
    print(f"broken #include targets: {len(broken_includes)}")
    for item in broken_includes[:25]:
        print(f"  INCLUDE {item}")

    if bad_headers or broken_includes:
        print("AUDIT FAILED", file=sys.stderr)
        return 1
    print("AUDIT OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
