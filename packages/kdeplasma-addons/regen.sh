#!/bin/bash
# Regenerate the kdeplasma-addons scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/kdeplasma-addons-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/kdeplasma-addons-work
#   patches/*.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/kdeplasma-addons/kdeplasma-addons-4.14.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/kdeplasma-addons-renamed
WORK=/tmp/kdeplasma-addons-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd kdeplasma-addons-4.14.3
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/kdeplasma-addons/dev-mod.py
python3 /workspace/packages/kdeplasma-addons/dev-genpatches.py
echo ">> done"
