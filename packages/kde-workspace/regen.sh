#!/bin/bash
# Regenerate the kde-workspace scratch baselines and patches, deterministically.
# Run INSIDE the kuaternity-dev container.
#
#   BASE = pristine tarball + rename_kqt.py            -> /tmp/kws-renamed
#   WORK = BASE + dev-mod.py                           -> /tmp/kws-work
#   patches/0001,0002,0003 = diff(BASE, WORK) via dev-genpatches.py
#
# rebrand-kuaternity.patch is hand written and not generated here.
set -euo pipefail

TARBALL=/workspace/packages/kde-workspace/kde-workspace-4.11.22.tar.xz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/kws-renamed
WORK=/tmp/kws-work

rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"
cd "$BASE"
tar xf "$TARBALL"
cd kde-workspace-4.11.22

echo ">> applying deterministic Kqt rename"
python3 "$RENAME" "$PWD" || true
if grep -RnE '^#include <(Qt|Q)[A-Za-z0-9_]*>' --include='*.cpp' --include='*.h' . ; then
  echo "ERROR: un-renamed Q*/Qt* includes remain after rename" >&2
  exit 1
fi

echo ">> resetting WORK from BASE and applying dev-mod.py"
cp -a "$BASE" "$WORK"
python3 /workspace/packages/kde-workspace/dev-mod.py

echo ">> regenerating patches"
python3 /workspace/packages/kde-workspace/dev-genpatches.py

echo ">> done"