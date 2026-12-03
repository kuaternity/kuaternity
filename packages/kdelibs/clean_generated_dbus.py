#!/usr/bin/env python3
"""Delete the (*.h, *.cpp, *.kmoc) triplets produced by qdbusxml2cpp / kconfig_compiler
so CMake's custom commands regenerate them after a code-generator fix."""
import subprocess
from pathlib import Path

BUILD = Path("/workspace/packages/kdelibs/src/kdelibs-4.14.38/build")
out = subprocess.run(
    ["bash", "-c", f"cd {BUILD} && grep -h '^\\.' -E 2>/dev/null; true; "
                   f"grep -rh '^[A-Za-z0-9_./]*\\.cpp: .*\\.xml' $(find . -name build.make) | sort -u"],
    capture_output=True, text=True)
bases = set()
for line in out.stdout.splitlines():
    base = line.split(":", 1)[0].strip()
    if base:
        bases.add(Path(base))

removed = []
for base in sorted(bases):
    for ext in (".h", ".cpp", ".kmoc"):
        p = BUILD / base.with_suffix(ext)
        p = p if p.exists() else BUILD / (str(base) + ext)
        if p.exists():
            p.unlink()
            removed.append(str(p))
print(f"deleted {len(removed)} files")
for r in removed:
    print(" ", r)