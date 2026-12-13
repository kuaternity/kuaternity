#!/bin/bash
# Regenerate the polkit-qt-1 scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/polkit-qt-1-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/polkit-qt-1-work
#   patches/0001-kqt4-find-package.patch      = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/polkit-qt-1/polkit-qt-1-0.103.0.tar.gz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/polkit-qt-1-renamed
WORK=/tmp/polkit-qt-1-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd polkit-qt-1-v0.103.0
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/polkit-qt-1/dev-mod.py
python3 /workspace/packages/polkit-qt-1/dev-genpatches.py
echo ">> done"
