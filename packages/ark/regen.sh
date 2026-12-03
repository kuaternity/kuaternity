#!/bin/bash
# Regenerate the ark scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/ark-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/ark-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/ark/ark-4.14.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/ark-renamed
WORK=/tmp/ark-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd ark-4.14.3
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/ark/dev-mod.py
python3 /workspace/packages/ark/dev-genpatches.py
echo ">> done"
