#!/bin/bash
# Regenerate the networkmanagement scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/networkmanagement-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/networkmanagement-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/networkmanagement/networkmanagement-0.9.0.11.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/networkmanagement-renamed
WORK=/tmp/networkmanagement-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd networkmanagement-0.9.0.11
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/networkmanagement/dev-mod.py
python3 /workspace/packages/networkmanagement/dev-genpatches.py
echo ">> done"
