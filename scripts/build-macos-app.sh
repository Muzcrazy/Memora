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
APP_DIR="${DIST_DIR}/Memora.app"
CONTENTS="${APP_DIR}/Contents"
MACOS_DIR="${CONTENTS}/MacOS"
RES_DIR="${CONTENTS}/Resources"
ICONSET_DIR="${DIST_DIR}/Memora.iconset"
SRC_ICON="${PROJECT_ROOT}/frontend/public/icon-512.png"

mkdir -p "${MACOS_DIR}" "${RES_DIR}" "${ICONSET_DIR}"

# Build .icns from icon-512.png
sips -z 128 128   "${SRC_ICON}" --out "${ICONSET_DIR}/ic07.png" >/dev/null
sips -z 256 256   "${SRC_ICON}" --out "${ICONSET_DIR}/ic08.png" >/dev/null
sips -z 512 512   "${SRC_ICON}" --out "${ICONSET_DIR}/ic09.png" >/dev/null
sips -z 1024 1024 "${SRC_ICON}" --out "${ICONSET_DIR}/ic10.png" >/dev/null

python3 - "${ICONSET_DIR}" "${RES_DIR}/Memora.icns" <<'PY'
import pathlib, struct, sys
src_dir = pathlib.Path(sys.argv[1])
out_path = pathlib.Path(sys.argv[2])
chunks = []
for tag, fname in [(b"ic07", "ic07.png"), (b"ic08", "ic08.png"), (b"ic09", "ic09.png"), (b"ic10", "ic10.png")]:
    data = (src_dir / fname).read_bytes()
    chunks.append(tag + struct.pack(">I", len(data) + 8) + data)
body = b"".join(chunks)
out_path.write_bytes(b"icns" + struct.pack(">I", len(body) + 8) + body)
PY
rm -rf "${ICONSET_DIR}"

cat > "${CONTENTS}/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>en</string>
  <key>CFBundleExecutable</key>
  <string>Memora</string>
  <key>CFBundleIconFile</key>
  <string>Memora.icns</string>
  <key>CFBundleIdentifier</key>
  <string>com.memora.desktop</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>Memora</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>${MEMORA_VERSION}</string>
  <key>CFBundleVersion</key>
  <string>${MEMORA_VERSION}</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>MemoraProjectRoot</key>
  <string>${PROJECT_ROOT}</string>
  <key>NSAppTransportSecurity</key>
  <dict>
    <key>NSAllowsLocalNetworking</key>
    <true/>
  </dict>
</dict>
</plist>
EOF

swiftc -O -module-cache-path /tmp/swift_module_cache "${PROJECT_ROOT}/macos/MemoraApp.swift" -framework AppKit -framework WebKit -o "${MACOS_DIR}/Memora"

# Build standalone portable PyInstaller backend (no hardcoded venv/workspace paths)
VERSION_FILE="${PROJECT_ROOT}/backend/VERSION"
cleanup_version_file() {
  rm -f "${VERSION_FILE}"
}
trap cleanup_version_file EXIT
printf '%s\n' "${MEMORA_VERSION}" > "${VERSION_FILE}"

cd "${PROJECT_ROOT}/backend"
"${PROJECT_ROOT}/backend/.venv/bin/pyinstaller" --noconfirm --clean "${PROJECT_ROOT}/backend/memora_backend.spec"
cleanup_version_file
trap - EXIT

# Embed standalone memora-backend inside Contents/Resources
rm -rf "${RES_DIR}/memora-backend" "${RES_DIR}/frontend" "${RES_DIR}/backend"
cp -a "${PROJECT_ROOT}/backend/dist/memora-backend" "${RES_DIR}/memora-backend"

# Create macOS DMG installer package with Applications symlink
DMG_STAGE="${DIST_DIR}/dmg_stage"
rm -rf "${DMG_STAGE}"
mkdir -p "${DMG_STAGE}"
cp -a "${APP_DIR}" "${DMG_STAGE}/Memora.app"
ln -s /Applications "${DMG_STAGE}/Applications"

DMG_PATH="${DIST_DIR}/Memora-${MEMORA_VERSION}-macOS.dmg"
rm -f "${DMG_PATH}"
hdiutil create -volname "Memora ${MEMORA_VERSION}" -srcfolder "${DMG_STAGE}" -ov -format UDZO "${DMG_PATH}" >/dev/null
rm -rf "${DMG_STAGE}"

echo "Built ${APP_DIR} and ${DMG_PATH}"
