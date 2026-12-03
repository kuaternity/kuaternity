#!/bin/bash
# Regenerate the phonon scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/phonon-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/phonon-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/phonon/phonon-4.9.1.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/phonon-renamed
WORK=/tmp/phonon-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd phonon-4.9.1
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/phonon/dev-mod.py
python3 /workspace/packages/phonon/dev-genpatches.py
echo ">> done"
