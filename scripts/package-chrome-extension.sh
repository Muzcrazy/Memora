#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if [[ -z "${MEMORA_VERSION:-}" ]]; then
  echo "ERROR: MEMORA_VERSION environment variable is required (e.g. MEMORA_VERSION=1.0.1)." >&2
  exit 1
fi
MEMORA_VERSION="$(python3 "${PROJECT_ROOT}/scripts/release_version.py" --validate "${MEMORA_VERSION}")"

DIST_DIR="${PROJECT_ROOT}/dist"
STAGE_DIR="${DIST_DIR}/chrome-extension-stage"
ZIP_PATH="${DIST_DIR}/Memora-Chrome-Extension-${MEMORA_VERSION}.zip"

rm -rf "${STAGE_DIR}" "${ZIP_PATH}"
mkdir -p "${STAGE_DIR}"
cp -R "${PROJECT_ROOT}/chrome-extension/." "${STAGE_DIR}/"

python3 "${PROJECT_ROOT}/scripts/release_version.py" \
  --update-manifest "${STAGE_DIR}/manifest.json" \
  --version "${MEMORA_VERSION}" >/dev/null

python3 - "${STAGE_DIR}" "${ZIP_PATH}" <<'PY'
import pathlib, sys, zipfile
stage = pathlib.Path(sys.argv[1])
out_zip = pathlib.Path(sys.argv[2])
with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    for p in sorted(stage.rglob("*")):
        if p.is_file():
            zf.write(p, p.relative_to(stage))
PY

rm -rf "${STAGE_DIR}"
echo "Built ${ZIP_PATH}"
