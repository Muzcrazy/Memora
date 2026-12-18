#!/usr/bin/env bash
set -euo pipefail

PLIST_PATH="${HOME}/Library/LaunchAgents/com.memora.app.plist"

if [ -f "${PLIST_PATH}" ]; then
  launchctl unload "${PLIST_PATH}" 2>/dev/null || true
  rm -f "${PLIST_PATH}"
  echo "Memora LaunchAgent unloaded and removed. Your vault data in ~/Library/Application Support/Memora was preserved."
else
  echo "No Memora LaunchAgent found at ${PLIST_PATH}."
fi
