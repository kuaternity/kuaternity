#!/bin/bash
# Regenerate the kdelibs scratch baselines and patches, deterministically.
# Run INSIDE the kuaternity-dev container.
#
#   BASE = pristine tarball + 0000-openssl-3-compat.patch (pre-rename) + rename_kqt.py
#   WORK = BASE + dev-mod.py
#   patches/0001..0009 + rebrand = diff(BASE, WORK) via dev-genpatches.py
#
# The OpenSSL 3.x patch MUST be applied before rename_kqt.py because it carries
# original Qt/Q spelling; rename_kqt.py then K-prefixes it like everything else.
set -euo pipefail

TARBALL=/workspace/packages/kdelibs/kdelibs-4.14.38.tar.xz
OPENSSL_PATCH=/workspace/packages/kdelibs/patches/0000-openssl-3-compat.patch
RENAME=/workspace/scripts/rename_kqt.py
BASE=/tmp/kdelibs-renamed
WORK=/tmp/kdelibs-work

rm -rf "$BASE" "$WORK"
mkdir -p "$BASE"
cd "$BASE"
tar xf "$TARBALL"
cd kdelibs-4.14.38

echo ">> applying OpenSSL 3.x patch (pre-rename)"
patch -p1 --forward < "$OPENSSL_PATCH"

echo ">> applying deterministic Kqt rename"
python3 "$RENAME" "$PWD" || true
if grep -RnE '^#include <(Qt|Q)[A-Za-z0-9_]*>' --include='*.cpp' --include='*.h' .; then
  echo "ERROR: un-renamed Q*/Qt* includes remain after rename" >&2
  exit 1
fi

echo ">> resetting WORK from BASE and applying dev-mod.py"
cp -a "$BASE" "$WORK"
python3 /workspace/packages/kdelibs/dev-mod.py

echo ">> regenerating patches"
python3 /workspace/packages/kdelibs/dev-genpatches.py

echo ">> done"