#!/bin/bash
# Regenerate the kmix scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/kmix-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/kmix-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/kmix/kmix-4.14.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/kmix-renamed
WORK=/tmp/kmix-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd kmix-4.14.3
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/kmix/dev-mod.py
python3 /workspace/packages/kmix/dev-genpatches.py
echo ">> done"
