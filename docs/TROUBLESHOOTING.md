# Troubleshooting Guide

## 1. Port 8742 Already in Use / Backend Won't Start
- Check what is listening: `lsof -i :8742`
- Check LaunchAgent logs:
  ```bash
  tail -n 50 ~/Library/Logs/Memora/memora.err.log
  tail -n 50 ~/Library/Logs/Memora/memora.out.log
  ```
- Restart the LaunchAgent:
  ```bash
  launchctl kickstart -k gui/$(id -u)/com.memora.app
  ```

## 2. Local Mac File Path Returns 403 Permission Denied
- Memora's LaunchAgent runs under its configured user account (e.g., `work2`) and cannot read files inside another macOS user's protected home directories (`/Users/<other>/Downloads/`).
- **Solutions:**
  1. Use **Add Files -> Upload / Drag & Drop**, OR
  2. Configure the shared import folder:
     ```bash
     sudo mkdir -p /Users/Shared/MemoraImports
     sudo chmod 1777 /Users/Shared/MemoraImports
     ```
     and use **Add Files -> Shared Folder**.

## 3. Ollama Shows Offline in Settings
- Start Ollama: `ollama serve`
- Verify models are pulled: `ollama list`
- Click **Refresh Status** in Memora **Settings**.

## 4. Semantic Search Returns Stale or Empty Results
- Click **Rebuild Semantic Index** in **Settings** (`POST /api/settings/reindex`) to rebuild the Qdrant secondary index from SQLite.

## 5. Chrome Extension Returns 401 Unauthorized
- Open Memora **Settings** (`http://127.0.0.1:8742/settings`), copy the **Local API Token**, paste it into the Chrome extension **Options** page, and click **Save & Verify Connection**.
