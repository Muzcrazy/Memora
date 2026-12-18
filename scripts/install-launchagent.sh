#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PLIST_DIR="${HOME}/Library/LaunchAgents"
PLIST_PATH="${PLIST_DIR}/com.memora.app.plist"
LOG_DIR="${HOME}/Library/Logs/Memora"

mkdir -p "${PLIST_DIR}" "${LOG_DIR}"
chmod +x "${PROJECT_ROOT}/scripts/start-memora.sh"

cat > "${PLIST_PATH}" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.memora.app</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>${PROJECT_ROOT}/scripts/start-memora.sh</string>
  </array>
  <key>WorkingDirectory</key>
  <string>${PROJECT_ROOT}/backend</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>${LOG_DIR}/memora.out.log</string>
  <key>StandardErrorPath</key>
  <string>${LOG_DIR}/memora.err.log</string>
</dict>
</plist>
EOF

launchctl unload "${PLIST_PATH}" 2>/dev/null || true
launchctl load "${PLIST_PATH}"

echo "Memora LaunchAgent installed and started."
echo "Open http://127.0.0.1:8742 in your browser."
