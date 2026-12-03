#!/usr/bin/env python3
"""Regenerate src/tools/kmoc/keywords.cpp from the renamed keyword table.

Qt 4.8.7 ships ``src/tools/moc/keywords.cpp`` as a generated 128-column
keyword-recognition state machine.  The generator (``util/generate_keywords.cpp``)
stores every keyword as a *string literal*; ``rename_kqt.py`` rewrites those
literals (``"Q_OBJECT"`` -> ``"KQ_OBJECT"``) because they are type-ish names,
but it cannot rewrite the pre-generated numeric state machine in
``keywords.cpp``.  The result is a ``kmoc`` that still only recognises the
unrenamed ``Q_*`` spellings and rejects every ``KQ_OBJECT`` class.

This script is a faithful Python port of ``makeTable()`` from
``util/generate_keywords.cpp``.  It parses the keyword list out of the
(already renamed) generator source and rewrites the generated tables in
``keywords.cpp`` while preserving the file's license header.
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path

KEYWORD_ARRAY_RE = re.compile(
    r"static const Keyword keywords\[\] = \{(.*?)\n\};", re.DOTALL
)
ENTRY_RE = re.compile(r'\{\s*("(?:[^"\\]|\\.)*")\s*,\s*("(?:[^"\\]|\\.)*")\s*\}')

IDENT_START = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_")
IDENT_CHAR = IDENT_START | set("0123456789")


def is_ident_start(ch: str) -> bool:
    return ch in IDENT_START


def is_ident_char(ch: str) -> bool:
    return ch in IDENT_CHAR


class State:
    __slots__ = ("token", "next", "nextindex", "defchar", "defnext", "ident")

    def __init__(self, token: str) -> None:
        self.token = token
        self.next = [0] * 128
        self.nextindex = 0
        self.defchar = 0
        self.defnext = 0
        self.ident: str | None = None

    def key(self) -> tuple:
        return (self.token, self.nextindex, self.defchar, self.defnext, self.ident)


def new_char_state(states: list[State], token: str, ch: str) -> None:
    """Port of the single-character newState() overload (no ident)."""
    nxt = states[0].next[ord(ch)]
    if not nxt:
        nxt = len(states)
        states.append(State(token))
        states[0].next[ord(ch)] = nxt
    else:
        states[nxt].token = token


def new_state(states: list[State], token: str, lexem: str) -> None:
    ident: str | None = None
    if is_ident_start(lexem[0]):
        ident = "CHARACTER"
    elif lexem[0] == "#":
        ident = "HASH"
    state = 0
    for idx, ch in enumerate(lexem):
        code = ord(ch)
        nxt = states[state].next[code]
        if not nxt:
            nxt = len(states)
            states.append(State(ident if ident else "INCOMPLETE"))
            states[state].next[code] = nxt
            states[nxt].ident = ident
        state = nxt
        following = lexem[idx + 1] if idx + 1 < len(lexem) else "\0"
        if ident and not is_ident_char(following):
            ident = None
    states[state].token = token


def parse_keywords(generator: Path) -> list[tuple[str, str]]:
    text = generator.read_text(encoding="utf-8", errors="surrogateescape")
    match = KEYWORD_ARRAY_RE.search(text)
    if not match:
        raise SystemExit(f"ERROR: keyword table not found in {generator}")
    entries: list[tuple[str, str]] = []
    for lexem_lit, token_lit in ENTRY_RE.findall(match.group(1)):
        entries.append((ast.literal_eval(lexem_lit), ast.literal_eval(token_lit)))
    if not entries:
        raise SystemExit(f"ERROR: no keywords parsed from {generator}")
    return entries


def build_table(entries: list[tuple[str, str]]) -> list[State]:
    states = [State("NOTOKEN")]
    for ch in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ_":
        new_char_state(states, "CHARACTER", ch)
    for ch in "0123456789":
        new_char_state(states, "DIGIT", ch)
    for lexem, token in entries:
        new_state(states, token, lexem)
    for ch in "0123456789":
        new_state(states, "FLOATING_LITERAL", "." + ch)

    transindex = -1
    for state in states:
        present = [(c, nxt) for c, nxt in enumerate(state.next) if nxt]
        if not present:
            continue
        if len(present) == 1:
            state.defchar, state.defnext = present[0]
            continue
        transindex += 1
        state.nextindex = transindex

    # Merge identical states, exactly as the C++ generator does.
    i = 0
    while i < len(states):
        j = i + 1
        while j < len(states):
            if states[i].key() == states[j].key():
                for state in states:
                    if state.defnext == j:
                        state.defnext = i
                    if state.defnext > j:
                        state.defnext -= 1
                    for c in range(128):
                        if state.next[c] == j:
                            state.next[c] = i
                        if state.next[c] > j:
                            state.next[c] -= 1
                del states[j]
                j -= 1
            j += 1
        i += 1
    return states


def render_trans(states: list[State]) -> str:
    rows: list[str] = []
    for index, state in enumerate(states):
        if index and not state.nextindex:
            continue
        cells = []
        for c in range(128):
            prefix = "," if c else ""
            if c and c % 16 == 0:
                prefix += "\n     "
            cells.append(f"{prefix}{state.next[c]}")
        rows.append("{" + "".join(cells) + "}")
    return (
        "static const short keyword_trans[][128] = {\n"
        + ",\n".join("    " + row for row in rows)
        + "\n};\n\n"
    )


def render_keywords(states: list[State]) -> str:
    rows = []
    for state in states:
        ident = state.ident if state.ident else "NOTOKEN"
        rows.append(
            f"    {{{state.token}, {state.nextindex}, {state.defchar}, "
            f"{state.defnext}, {ident}}}"
        )
    return (
        "static const struct\n"
        "{\n"
        "   Token token;\n"
        "   short next;\n"
        "   char defchar;\n"
        "   short defnext;\n"
        "   Token ident;\n"
        "} keywords[] = {\n"
        + ",\n".join(rows)
        + "\n};\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    parser.add_argument("keywords", type=Path)
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args()

    entries = parse_keywords(args.generator)
    states = build_table(entries)
    body = "// auto generated\n// DO NOT EDIT.\n\n" + render_trans(states) + render_keywords(states)

    original = args.keywords.read_text(encoding="utf-8", errors="surrogateescape")
    marker = original.find("// auto generated\n// DO NOT EDIT.")
    if marker < 0:
        raise SystemExit(f"ERROR: generated-table marker not found in {args.keywords}")
    updated = original[:marker] + body

    if args.check:
        if original != updated:
            raise SystemExit(f"ERROR: {args.keywords} is stale")
        print(f"OK: {args.keywords} matches generator ({len(entries)} keywords, {len(states)} states)")
        return 0

    args.keywords.write_text(updated, encoding="utf-8", errors="surrogateescape")
    print(f"regenerated {args.keywords}: {len(entries)} keywords, {len(states)} states")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
