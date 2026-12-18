# Memora Screenshots

Live browser screenshots of the running UI (Dashboard, My Vault, Memory AI, Global AI Drawer, Add Files, PDF Preview, Collections, and Dark/Light themes) were not automatically captured during release preparation because Chrome remote debugging (`chrome://inspect/#remote-debugging` / `DevToolsActivePort`) was unavailable in the headless build environment.

To capture and add screenshots locally:
1. Launch Memora (`http://127.0.0.1:8742`) in Chrome or `Memora.app`.
2. Use an empty/demo vault (`MEMORA_DATA_DIR=/tmp/memora_demo`) so no personal notes, paths, or API tokens appear.
3. Save sanitized PNG screenshots into `docs/screenshots/` and link them from `README.md`.
