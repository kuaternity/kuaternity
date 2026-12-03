#!/bin/bash
# Regenerate the kate scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/kate-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/kate-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/kate/kate-4.14.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/kate-renamed
WORK=/tmp/kate-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd kate-4.14.3
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/kate/dev-mod.py
python3 /workspace/packages/kate/dev-genpatches.py
echo ">> done"
