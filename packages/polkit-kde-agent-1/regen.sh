#!/bin/bash
# Regenerate the polkit-kde-agent-1 scratch baselines and patches, deterministically.
#   BASE = pristine tarball + rename_kqt.py   -> /tmp/polkit-kde-agent-1-renamed
#   WORK = BASE + dev-mod.py                  -> /tmp/polkit-kde-agent-1-work
#   patches/0001-kde4-and-polkitqt-1-paths.patch = diff(BASE, WORK)
set -euo pipefail
TARBALL=/workspace/packages/polkit-kde-agent-1/polkit-kde-agent-1-0.99.0.tar.gz
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/polkit-kde-agent-1-renamed
WORK=/tmp/polkit-kde-agent-1-work
rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"; cd "$BASE"
tar xf "$TARBALL"
cd polkit-kde-agent-1-v0.99.0
python3 "$RENAME" "$PWD" || true
cp -a "$BASE" "$WORK"
python3 /workspace/packages/polkit-kde-agent-1/dev-mod.py
python3 /workspace/packages/polkit-kde-agent-1/dev-genpatches.py
echo ">> done"
