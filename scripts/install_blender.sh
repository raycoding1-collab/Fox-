#!/usr/bin/env bash
set -euo pipefail

BLENDER_VERSION="5.2.5"
BLENDER_SERIES="5.2"
TARBALL="blender-${BLENDER_VERSION}-linux-x64.tar.xz"
EXPECTED_SHA256="6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204"
BASE_URL="https://download.blender.org/release/Blender${BLENDER_SERIES}"

INSTALL_DIR="${BLENDER_DIR:-$HOME/.local/blender-${BLENDER_VERSION}}"
CACHE_DIR="${BLENDER_CACHE_DIR:-$HOME/.cache/blender-downloads}"

if [[ -x "${INSTALL_DIR}/blender" ]]; then
  INSTALLED_VER="$("${INSTALL_DIR}/blender" --version | head -n 1 || true)"
  if [[ "${INSTALLED_VER}" == *"Blender ${BLENDER_VERSION}"* ]]; then
    echo "Blender ${BLENDER_VERSION} already installed at ${INSTALL_DIR}/blender"
    exit 0
  fi
fi

mkdir -p "${CACHE_DIR}" "${INSTALL_DIR}"

TAR_PATH="${CACHE_DIR}/${TARBALL}"

# Reuse sandbox audit download if already present locally
if [[ ! -f "${TAR_PATH}" && -f "$HOME/.local/blender-audit/${TARBALL}" ]]; then
  cp "$HOME/.local/blender-audit/${TARBALL}" "${TAR_PATH}"
fi

if [[ ! -f "${TAR_PATH}" ]]; then
  echo "Downloading ${BASE_URL}/${TARBALL}..."
  curl -fL --retry 3 --retry-delay 5 -o "${TAR_PATH}" "${BASE_URL}/${TARBALL}"
fi

echo "Verifying SHA256 checksum..."
echo "${EXPECTED_SHA256}  ${TAR_PATH}" | sha256sum -c -

echo "Extracting Blender ${BLENDER_VERSION} to ${INSTALL_DIR}..."
rm -rf "${INSTALL_DIR:?}"/*
tar -xf "${TAR_PATH}" --strip-components=1 -C "${INSTALL_DIR}"

"${INSTALL_DIR}/blender" --version | head -n 4
echo "BLENDER_BIN=${INSTALL_DIR}/blender"
