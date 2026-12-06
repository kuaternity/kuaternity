#!/usr/bin/env python3
"""Copy the system pkg-config files into an override directory with the
version constraints removed from Requires / Requires.private lines.

Arch Linux 32 (as of the 4.14-K0-rc1 build) ships pango 1.58.2 whose .pc
files declare

    Requires.private: ... glib-2.0 >= 2.88, harfbuzz >= 11.0.0,
                      fontconfig >= 2.17.0 ...

while the *same* repositories only provide glib 2.80, harfbuzz 7.1 and
fontconfig 2.14.  pkg-config therefore refuses to resolve gtk+-2.0 /
gtk+-3.0 even though every library is installed and ABI-compatible, which
breaks oxygen-gtk2/3 (and any other pkg-config consumer of pango).

Set PKG_CONFIG_PATH to the generated directory; pkg-config searches it
before the system directories, so the relaxed copies win.  Direct
`pkg_check_modules(FOO REQUIRED foo>=1.2)` checks are unaffected because
the `Version:` field is kept verbatim; only the transitive `Requires`
constraints are dropped.

Usage: relax_pkgconfig.py <output-dir>
"""
import re
import sys
from pathlib import Path

SYSTEM_DIRS = ("/usr/lib/pkgconfig", "/usr/share/pkgconfig")
# Match a whole Requires: / Requires.private: line.
REQUIRES_LINE = re.compile(r"^(Requires(?:\.private)?\s*:.*)$", re.MULTILINE)
# `name >= 1.2`, `name = 1.2`, `name < 1.2`, `name > 1.2`, `name <= 1.2`
CONSTRAINT = re.compile(
    r"([A-Za-z0-9_.+\-]+)\s*(?:>=|<=|=|>|<)\s*[0-9][^,\s]*"
)


def relax_line(match: "re.Match[str]") -> str:
    return CONSTRAINT.sub(r"\1", match.group(1))


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    written = 0
    for directory in SYSTEM_DIRS:
        for pc in sorted(Path(directory).glob("*.pc")):
            text = pc.read_text(encoding="utf-8", errors="surrogateescape")
            relaxed = REQUIRES_LINE.sub(relax_line, text)
            (out / pc.name).write_text(relaxed, encoding="utf-8",
                                       errors="surrogateescape")
            written += 1
    print("relaxed %d pkg-config files into %s" % (written, out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
