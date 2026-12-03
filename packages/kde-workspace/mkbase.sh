#!/bin/bash
# Build the pristine BASE tree: tarball extract + deterministic Kqt rename.
set -e
BASE=/tmp/kws-renamed
rm -rf "$BASE"
mkdir -p "$BASE"
cd "$BASE"
tar xf /workspace/packages/kde-workspace/kde-workspace-4.11.22.tar.xz
cd kde-workspace-4.11.22
echo ">> applying deterministic Kqt rename"
python3 /workspace/scripts/rename_kqt.py "$PWD" || true
echo ">> checking for un-renamed includes"
if grep -RnE '^#include <(Qt|Q)[A-Za-z0-9_]*>' --include='*.cpp' --include='*.h' . ; then
  echo "ERROR: un-renamed Q*/Qt* includes remain" >&2
  exit 1
fi
echo ">> BASE ready at $BASE"