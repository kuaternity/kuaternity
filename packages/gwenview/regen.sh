#!/bin/bash
# Regenerate the gwenview scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/gwenview-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/gwenview-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/gwenview/gwenview-4.14.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/gwenview-renamed
WORK=/tmp/gwenview-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd gwenview-4.14.3
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/gwenview/dev-mod.py
python3 /workspace/packages/gwenview/dev-genpatches.py
echo ">> done"
