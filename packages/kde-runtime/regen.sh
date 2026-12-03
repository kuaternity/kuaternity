#!/bin/bash
# Regenerate the kde-runtime scratch baselines and patches, deterministically.
# Run INSIDE the kuaternity-dev container.
#
#   BASE = pristine tarball + rename_kqt.py
#   WORK = BASE + dev-mod.py
#   patches/0001,0002 = diff(BASE, WORK) via dev-genpatches.py
set -euo pipefail

TARBALL=/workspace/packages/kde-runtime/kde-runtime-17.08.3.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/krt-renamed
WORK=/tmp/krt-work

rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"
cd "$BASE"
tar xf "$TARBALL"
cd kde-runtime-17.08.3

echo ">> applying deterministic Kqt rename"
python3 "$RENAME" "$PWD" || true
if grep -RnE '^#include <(Qt|Q)[A-Za-z0-9_]*>' --include='*.cpp' --include='*.h' .; then
  echo "ERROR: un-renamed Q*/Qt* includes remain after rename" >&2
  exit 1
fi

echo ">> resetting WORK from BASE and applying dev-mod.py"
cp -a "$BASE" "$WORK"
python3 /workspace/packages/kde-runtime/dev-mod.py

echo ">> regenerating patches"
python3 /workspace/packages/kde-runtime/dev-genpatches.py

echo ">> done"