#!/usr/bin/env python3
"""Scan Kqt's bundled 3rdparty JavaScriptCore for Q* identifiers that the
deterministic rename cannot see, and report which KQ* equivalents exist."""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "src/3rdparty/javascriptcore")
toks = {}
for p in list(root.rglob("*.h")) + list(root.rglob("*.cpp")):
    s = p.read_text(errors="replace")
    s = re.sub(r"//.*", "", s)
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r'"(\\.|[^"\\])*"', '""', s)
    for m in re.finditer(r"\b(Q[A-Za-z0-9_]*)\b", s):
        toks.setdefault(m.group(1), set()).add(str(p))

print(f"# {len(toks)} distinct Q* tokens in {root}")
for t in sorted(toks):
    print(f"{t}\t{len(toks[t])}")