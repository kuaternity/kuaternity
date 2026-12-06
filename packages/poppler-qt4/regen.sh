#!/bin/bash
# Regenerate the poppler-qt4 scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/poppler-qt4-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/poppler-qt4-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/poppler-qt4/poppler-0.59.0.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/poppler-qt4-renamed
WORK=/tmp/poppler-qt4-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd poppler-0.59.0
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/poppler-qt4/dev-mod.py
python3 /workspace/packages/poppler-qt4/dev-genpatches.py
echo ">> done"