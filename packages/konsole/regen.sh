#!/bin/bash
# Regenerate the konsole scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/konsole-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/konsole-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/konsole/konsole-4.14.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/konsole-renamed
WORK=/tmp/konsole-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd konsole-4.14.3
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/konsole/dev-mod.py
python3 /workspace/packages/konsole/dev-genpatches.py
echo ">> done"
