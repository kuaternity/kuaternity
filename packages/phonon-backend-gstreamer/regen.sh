#!/bin/bash
set -euo pipefail
A=phonon-backend-gstreamer
V=4.8.0
TARBALL=/workspace/packages/$A/$A-$V.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/$A-renamed
WORK=/tmp/$A-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd $A-$V
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/$A/dev-mod.py
python3 /workspace/packages/$A/dev-genpatches.py
echo ">> done"
