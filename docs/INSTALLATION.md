# Memora Installation Guide

Memora can be installed either as a **prebuilt macOS application** or **from source** for local development.

---

## Option A: Prebuilt macOS Application (DMG)

1. Download `Memora-1.0.0-macOS.dmg` from the GitHub Release.
2. Double-click the `.dmg` and drag **Memora.app** into `/Applications`.
3. Right-click **Memora.app** -> **Open** on first launch (unsigned local build).
4. `Memora.app` automatically starts the local backend if it is not already running, avoids duplicate processes, and shuts down cleanly on Quit (`Cmd+Q`).

### Optional: Background Auto-Start (LaunchAgent)
To keep Memora running in the background on login (recommended if you use the Chrome extension):
```bash
./scripts/install-launchagent.sh
```
To uninstall auto-start without deleting your data:
```bash
./scripts/uninstall-launchagent.sh
```

---

## Option B: Clean Source Installation

### 1. Prerequisites
```bash
brew install tesseract ollama
```
Ensure Python 3.12+ and Node.js 20+ are installed.

### 2. Backend Setup
```bash
git clone <your-repo-url> memora
cd memora/backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
```

### 3. Frontend Build
```bash
cd ../frontend
npm install
npm run build
```

### 4. Start Memora
```bash
cd ..
./scripts/start-memora.sh
```
Open `http://127.0.0.1:8742` in your browser.

### 5. Build `Memora.app` and `.dmg` from Source (macOS)
```bash
./scripts/build-macos-app.sh
```
Outputs `dist/Memora.app` and `dist/Memora-1.0.0-macOS.dmg`.

---

## Chrome Extension Installation
1. Open `chrome://extensions` and enable **Developer mode**.
2. Click **Load unpacked** and choose `chrome-extension/`.
3. Open `http://127.0.0.1:8742/settings` and copy your **Local API Token**.
4. Open the extension's **Options** page, enter `http://127.0.0.1:8742` and your token, and click **Save & Verify Connection**.

## Mobile / PWA Usage
1. Start Memora on your LAN interface when needed: `MEMORA_HOST=0.0.0.0 ./scripts/start-memora.sh`
2. Open `http://<your-mac-lan-ip>:8742` on your mobile device and install to Home Screen.
3. Share links into `/share` and authenticate once using your **Local API Token**.

## Multi-User macOS Shared Folder (Optional)
If using two macOS accounts (e.g., `muzamil` and `work2`), create a shared drop folder:
```bash
sudo mkdir -p /Users/Shared/MemoraImports
sudo chmod 1777 /Users/Shared/MemoraImports
```
