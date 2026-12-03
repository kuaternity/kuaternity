#!/usr/bin/env bash
# Download and verify every upstream tarball listed in AGENTS.md.
# Intended to run inside kuaternity-dev against the bind-mounted /workspace.

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
SOURCES_DIR="${SOURCES_DIR:-${REPO_ROOT}/sources}"
SUMS_FILE="${SOURCES_DIR}/SHA256SUMS"

command -v curl >/dev/null 2>&1 || { echo "ERROR: curl is required" >&2; exit 1; }
command -v sha256sum >/dev/null 2>&1 || { echo "ERROR: sha256sum is required" >&2; exit 1; }

mkdir -p "${SOURCES_DIR}"

declare -a TMP_FILES=()
cleanup() {
  if ((${#TMP_FILES[@]} > 0)); then
    rm -f -- "${TMP_FILES[@]}"
  fi
}
trap cleanup EXIT

verify_sha256() {
  local file="$1" expected="$2" actual
  actual="$(sha256sum -- "${file}" | awk '{print $1}')"
  [[ "${actual}" == "${expected}" ]]
}

download_and_verify() {
  local name="$1" url="$2" expected="$3"
  local dest="${SOURCES_DIR}/${name}"
  local tmp="${SOURCES_DIR}/.${name}.part.$$"

  if [[ -f "${dest}" ]] && verify_sha256 "${dest}" "${expected}"; then
    printf '  [cached]   %s\n' "${name}"
    return 0
  fi

  printf '  [download] %s\n' "${name}"
  TMP_FILES+=("${tmp}")
  curl --fail --location --retry 5 --retry-delay 2 --connect-timeout 30 \
       --output "${tmp}" "${url}"

  if ! verify_sha256 "${tmp}" "${expected}"; then
    printf 'ERROR: SHA-256 mismatch for %s\n' "${name}" >&2
    printf '  expected: %s\n' "${expected}" >&2
    printf '  actual:   %s\n' "$(sha256sum -- "${tmp}" | awk '{print $1}')" >&2
    return 1
  fi

  mv -f -- "${tmp}" "${dest}"
  printf '  [verified] %s\n' "${name}"
}

SUMS_TMP="${SOURCES_DIR}/.SHA256SUMS.part.$$"
TMP_FILES+=("${SUMS_TMP}")
: > "${SUMS_TMP}"

count=0
printf 'Fetching Kuaternity sources into %s\n' "${SOURCES_DIR}"

# Hashes are pinned from the upstream *.sha256 sidecars for the exact URLs below.
while IFS=$'\t' read -r name url expected; do
  [[ -z "${name}" ]] && continue
  count=$((count + 1))
  download_and_verify "${name}" "${url}" "${expected}"
  printf '%s  %s\n' "${expected}" "${name}" >> "${SUMS_TMP}"
done <<'MANIFEST'
qt-everywhere-opensource-src-4.8.7.tar.gz	https://download.qt.io/archive/qt/4.8/4.8.7/qt-everywhere-opensource-src-4.8.7.tar.gz	e2882295097e47fe089f8ac741a95fef47e0a73a3f3cdf21b56990638f626ea0
kdelibs-4.14.38.tar.xz	https://download.kde.org/Attic/applications/17.08.3/src/kdelibs-4.14.38.tar.xz	37fd43a34e8118406e03a5d0e53f4a03c8aa50b219e8484a5d42349dc0f2c3fe
kde-workspace-4.11.22.tar.xz	https://download.kde.org/Attic/applications/15.08.0/src/kde-workspace-4.11.22.tar.xz	f035334e843d67ee88551ae9e6c5f64bf7b1edfe311b12501575fe74be0b03b7
kde-runtime-17.08.3.tar.xz	https://download.kde.org/Attic/applications/17.08.3/src/kde-runtime-17.08.3.tar.xz	682c18afb11cda41288c4508831cb59797417b9d81ea916e0e99722ebe9bce96
kde-baseapps-16.08.3.tar.xz	https://download.kde.org/Attic/applications/16.08.3/src/kde-baseapps-16.08.3.tar.xz	47e9bb15c64495392625d69af9ac7e00644caa52c98c7187489a7c569ec842a1
automoc4-0.9.88.tar.bz2	https://download.kde.org/Attic/automoc4/0.9.88/automoc4-0.9.88.tar.bz2	234116f4c05ae21d828594d652b4c4a052ef75727e2d8a4f3a4fb605de9e4c49
phonon-4.9.1.tar.xz	https://download.kde.org/Attic/phonon/4.9.1/phonon-4.9.1.tar.xz	67bee986f85ca8b575186c8ba58a85886cb3b1c3567c86a118d56129f221e69c
kactivities-4.13.3.tar.xz	https://download.kde.org/Attic/4.13.3/src/kactivities-4.13.3.tar.xz	c7cb9d023f6e5cd01d76568c3590303ea3ecb4ebe9535b31862957846f5e898a
MANIFEST

mv -f -- "${SUMS_TMP}" "${SUMS_FILE}"

# Final independent verification pass from the generated manifest.
(
  cd -- "${SOURCES_DIR}"
  sha256sum --check --status "${SUMS_FILE}"
)

printf '\nAll %d tarballs are present and SHA-256 verified.\n' "${count}"
printf 'Manifest: %s\n' "${SUMS_FILE}"
