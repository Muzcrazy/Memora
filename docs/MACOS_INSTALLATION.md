# macOS Installation Guide (Apple Silicon)

## Option 1 — Prebuilt DMG (`Memora-1.0.0-macOS.dmg`)
1. Download `Memora-1.0.0-macOS.dmg` from the GitHub Release.
2. Open the DMG and drag **Memora.app** to **Applications**.
3. On first launch, right-click **Memora.app** -> **Open** (for unsigned local builds).
4. `Memora.app` embeds the standalone `memora-backend` PyInstaller runtime and `frontend/dist`, starts automatically on `http://127.0.0.1:8742`, and stores data in `~/Library/Application Support/Memora/`.

## Option 2 — Background LaunchAgent
```bash
./scripts/install-launchagent.sh
```
Remove auto-start without touching your vault:
```bash
./scripts/uninstall-launchagent.sh
```

## Optional Dependencies
- **Ollama (local AI & embeddings):**
  ```bash
  brew install ollama
  ollama serve
  ollama pull qwen2.5:7b-instruct
  ollama pull nomic-embed-text
  ```
- **Tesseract (scanned PDF & image OCR):**
  ```bash
  brew install tesseract
  ```
