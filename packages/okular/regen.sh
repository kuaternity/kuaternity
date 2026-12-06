#!/bin/bash
# Regenerate the okular scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/okular-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/okular-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/okular/okular-4.14.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/okular-renamed
WORK=/tmp/okular-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd okular-4.14.3
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/okular/dev-mod.py
python3 /workspace/packages/okular/dev-genpatches.py
echo ">> done"