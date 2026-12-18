# Windows 10/11 Installation Guide (x64)

## Option 1 — Prebuilt Installer (`Memora-Setup-1.0.0.exe`)
1. Download `Memora-Setup-1.0.0.exe` from the GitHub Release (built by the `release-windows.yml` GitHub Actions workflow on `windows-latest`).
2. Run `Memora-Setup-1.0.0.exe`.
   - Creates Start Menu and Desktop shortcuts.
   - Bundles the standalone `memora-backend.exe` (no manual Python installation required).
3. Launch **Memora** from the Desktop or Start Menu.
   - System tray icon provides quick access, `Start at Login` toggle, and clean Quit.
   - Single-instance lock prevents duplicate backend processes.

## Windows Data Directory
All user data is stored separately from the program installation directory at:
```
%LOCALAPPDATA%\Memora\
├── memora.db
├── files\
├── thumbnails\
├── qdrant\
├── backups\
└── logs\
```
Uninstalling Memora **preserves** `%LOCALAPPDATA%\Memora\` so your vault is never lost.

## Optional: Local AI with Ollama on Windows
1. Install Ollama for Windows from https://ollama.com/download/windows
2. Open PowerShell / Command Prompt and pull Memora's configured models:
   ```powershell
   ollama pull qwen2.5:7b-instruct
   ollama pull nomic-embed-text
   ```
3. If Ollama is not installed or offline, Memora still captures URLs/files and searches via SQLite FTS5.
