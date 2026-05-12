#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${TARGET_DIR:-/home/shingoony/project/startup}"
TARGET_USER="${TARGET_USER:-shingoony}"
TARGET_GROUP="${TARGET_GROUP:-shingoony}"

usage() {
  cat <<EOF
Usage:
  ./copy_to_shingoony.sh

Environment overrides:
  TARGET_DIR    Destination directory. Default: /home/shingoony/project/startup
  TARGET_USER   Destination owner user. Default: shingoony
  TARGET_GROUP  Destination owner group. Default: shingoony
EOF
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ "${SOURCE_DIR}" == "${TARGET_DIR}" ]]; then
  echo "Source and target are the same: ${SOURCE_DIR}" >&2
  exit 1
fi

if ! id "${TARGET_USER}" >/dev/null 2>&1; then
  echo "Target user does not exist: ${TARGET_USER}" >&2
  exit 1
fi

if ! getent group "${TARGET_GROUP}" >/dev/null 2>&1; then
  echo "Target group does not exist: ${TARGET_GROUP}" >&2
  exit 1
fi

if ! command -v rsync >/dev/null 2>&1; then
  echo "rsync is required but not installed." >&2
  exit 1
fi

SUDO=()
if [[ "${EUID}" -ne 0 ]]; then
  SUDO=(sudo)
fi

echo "Source: ${SOURCE_DIR}"
echo "Target: ${TARGET_DIR}"
echo "Owner:  ${TARGET_USER}:${TARGET_GROUP}"

"${SUDO[@]}" mkdir -p "${TARGET_DIR}"
"${SUDO[@]}" rsync -a "${SOURCE_DIR}/" "${TARGET_DIR}/"
"${SUDO[@]}" chown -R "${TARGET_USER}:${TARGET_GROUP}" "${TARGET_DIR}"

echo "Copy complete."
