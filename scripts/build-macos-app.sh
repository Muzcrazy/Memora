#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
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
  <string>1.0.0</string>
  <key>CFBundleVersion</key>
  <string>1.0.0</string>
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

# Embed frontend/dist and self-contained backend inside Contents/Resources
mkdir -p "${RES_DIR}/frontend" "${RES_DIR}/backend"
rm -rf "${RES_DIR}/frontend/dist" "${RES_DIR}/backend/app" "${RES_DIR}/backend/alembic" "${RES_DIR}/backend/.venv"
cp -R "${PROJECT_ROOT}/frontend/dist" "${RES_DIR}/frontend/dist"
cp -R "${PROJECT_ROOT}/backend/app" "${RES_DIR}/backend/app"
cp -R "${PROJECT_ROOT}/backend/alembic" "${RES_DIR}/backend/alembic"
cp "${PROJECT_ROOT}/backend/alembic.ini" "${RES_DIR}/backend/alembic.ini"
cp "${PROJECT_ROOT}/backend/requirements.txt" "${RES_DIR}/backend/requirements.txt"
cp -a "${PROJECT_ROOT}/backend/.venv" "${RES_DIR}/backend/.venv"

# Create macOS DMG installer package with Applications symlink
DMG_STAGE="${DIST_DIR}/dmg_stage"
rm -rf "${DMG_STAGE}"
mkdir -p "${DMG_STAGE}"
cp -a "${APP_DIR}" "${DMG_STAGE}/Memora.app"
ln -s /Applications "${DMG_STAGE}/Applications"

DMG_PATH="${DIST_DIR}/Memora-1.0.0-macOS.dmg"
rm -f "${DMG_PATH}"
hdiutil create -volname "Memora 1.0.0" -srcfolder "${DMG_STAGE}" -ov -format UDZO "${DMG_PATH}" >/dev/null
rm -rf "${DMG_STAGE}"

echo "Built ${APP_DIR} and ${DMG_PATH}"
