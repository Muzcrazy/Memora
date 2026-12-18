# Memora — Your Personal Internet & Knowledge Memory

> **Capture anything. Recall why it mattered.**  
> A local-first personal knowledge management system that captures websites, repositories, videos, documents, images and code, and makes everything searchable through local AI.

[![Release v1.0.0](https://img.shields.io/badge/release-v1.0.0-D8A84F?style=flat-square)](https://github.com/Muzcrazy/Memora/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)

![Memora Dashboard](docs/screenshots/dashboard.png)

---

## 1. Introduction

**Memora** is a private, local-first personal internet and file memory application built for developers, researchers, and builders. Instead of losing track of why you bookmarked a GitHub repo, YouTube video, article, or PDF, Memora stores your original URL or file alongside your **personal note**, extracts content locally, enriches it with **Ollama** when available, and indexes everything in **SQLite FTS5** and **Qdrant** for hybrid retrieval.

## 2. Problem Statement

Browser bookmarks, scattered screenshots, and downloaded PDFs quickly become unsearchable graveyards. Cloud bookmarking tools lock your knowledge behind subscriptions and send your personal notes to external servers. Memora solves this by keeping **100% of your vault, files, embeddings, and AI inference on your own machine**.

## 3. Key Features

- **Quick Capture & Conversational Bulk Capture:** Save single URLs or paste multiple URLs with descriptions into Memory AI to review an interactive batch preview before committing.
- **Universal File & Media Vault:** Drag-and-drop, upload, browse a shared macOS folder (`/Users/Shared/MemoraImports`), or use the native macOS `NSOpenPanel` picker (`Cmd+O`) for PDFs (with page numbers & scanned-page Tesseract OCR), images (PNG/JPG/WEBP/GIF with OCR & thumbnails), DOCX, CSV/XLSX, Markdown/TXT, and source code.
- **Intelligent GitHub Thumbnails:** Extracts README screenshots/banners and repository Open Graph previews, filtering out badges and owner avatars, with an official GitHub fallback.
- **Hybrid Search & Memory AI:** Combines SQLite FTS5 keyword search with Qdrant vector similarity (Reciprocal Rank Fusion) and cites exact saved sources.
- **Global AI Assistant (`Cmd+J`):** Accessible from every page with `Current Context` (current resource/collection) and `Entire Memora` modes.
- **Chrome Extension (Manifest V3) & Mobile PWA:** Save tabs, links, and selected text from Chrome, or share links from mobile via the PWA Web Share Target (`/share`) secured by `X-Memora-Token`.
- **Native macOS Desktop App & LaunchAgent:** Branded `Memora.app` bundle (`Memora-1.0.0-macOS.dmg`) and background LaunchAgent for zero-terminal everyday use.

## 4. Screenshots

### Light & Dark Themes
| Obsidian Dark Dashboard | Alabaster Light Dashboard |
|---|---|
| ![Dashboard Dark](docs/screenshots/dashboard.png) | ![Dashboard Light](docs/screenshots/dashboard-light.png) |

### Vault, Resource Details & File Import
| My Vault | PDF & Resource Details | Add Files Modal |
|---|---|---|
| ![My Vault](docs/screenshots/vault.png) | ![Resource Details](docs/screenshots/resource-details.png) | ![Add Files](docs/screenshots/add-files.png) |

### Memory AI, Global Assistant, Collections & Settings
| Memory AI | Global AI Drawer (`Cmd+J`) | Collections | Settings |
|---|---|---|---|
| ![Memory AI](docs/screenshots/memory-ai.png) | ![Global Assistant](docs/screenshots/global-assistant.png) | ![Collections](docs/screenshots/collections.png) | ![Settings](docs/screenshots/settings.png) |

## 5. Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide React, `react-markdown`, `remark-gfm`
- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Uvicorn
- **Storage & Search:** SQLite (WAL mode + FTS5) as primary source of truth, embedded local Qdrant (`qdrant-client`) for semantic search
- **Extraction & OCR:** BeautifulSoup4, Trafilatura, PyMuPDF, Pillow, pytesseract + Tesseract OCR, python-docx, openpyxl
- **Local AI:** Ollama (`/api/chat` and `/api/embed`)
- **Desktop & Browser:** Swift/AppKit/WKWebView (`Memora.app`), Chrome Manifest V3 Extension, PWA (`manifest.webmanifest` + `sw.js`)

## 6. Architecture

```mermaid
flowchart LR
    UI["React PWA / Memora.app / Chrome Ext"] -->|HTTP + X-Memora-Token| API["FastAPI Backend (127.0.0.1:8742)"]
    API --> SQLite["SQLite WAL + FTS5 (Source of Truth)"]
    API --> Files["Local File & Thumbnail Store"]
    API --> Ext["URL / GitHub / PDF / OCR Extractors"]
    Ext --> Ollama["Local Ollama (Qwen + Embeddings)"]
    API --> Qdrant["Local Qdrant Vector Index"]
    Ollama --> Qdrant
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for full details.

## 7. Installation Prerequisites

- **macOS 13+** (Apple Silicon or Intel; prebuilt `Memora.app` targets `arm64`)
- **Python 3.12** (or `uv`)
- **Node.js 20+** and `npm`
- **Tesseract OCR** (for scanned PDFs and image OCR): `brew install tesseract`
- **Ollama** (optional, for local AI enrichment and embeddings): `brew install ollama`

## 8. Desktop Installation (macOS & Windows)

- **GitHub Releases:** Download installers from [Memora Releases](https://github.com/Muzcrazy/Memora/releases).
- **macOS (Apple Silicon):** Open `Memora-1.0.0-macOS.dmg` from the GitHub Release, drag `Memora.app` to `/Applications`, and launch it (or run `./scripts/install-launchagent.sh` for background login auto-start). See [docs/MACOS_INSTALLATION.md](docs/MACOS_INSTALLATION.md).
- **Windows 10/11 (x64):** Run `Memora-Setup-1.0.0.exe` from the GitHub Release (built via `.github/workflows/release-windows.yml`; Windows GUI testing on a physical Windows machine is pending). User data is stored in `%LOCALAPPDATA%\Memora\`. See [docs/WINDOWS_INSTALLATION.md](docs/WINDOWS_INSTALLATION.md).

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for source-development setup.

## 9. Chrome Extension Installation

1. Open `chrome://extensions` and enable **Developer mode**.
2. Click **Load unpacked** and select `chrome-extension/`.
3. Copy your **Local API Token** from Memora **Settings** (`http://127.0.0.1:8742/settings`).
4. Open the extension's **Options** page, paste the token, and click **Save & Verify Connection**.

## 10. Ollama Setup & Model Installation

```bash
brew install ollama
ollama serve
ollama pull qwen2.5:7b-instruct
ollama pull nomic-embed-text
```

Memora automatically detects available local models and continues capturing, searching, and managing your vault even when Ollama is offline. See [docs/OLLAMA_MODELS.md](docs/OLLAMA_MODELS.md).

## 11. Qdrant and SQLite

- **SQLite (`memora.db`):** Primary source of truth for all resources, personal notes, collections, tags, action checklists, file metadata, and conversations, indexed with **FTS5**.
- **Qdrant (`qdrant/`):** Rebuildable secondary semantic index storing embeddings for resources, personal notes, AI summaries, and document chunks. Can be rebuilt anytime via **Settings -> Rebuild Semantic Index** (`POST /api/settings/reindex`).

## 12. Local Development Setup

```bash
# 1. Backend
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8742 --reload

# 2. Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

## 13. Backup and Restore

Export or restore your entire vault as JSON from **Settings** or via `/api/settings/backup` and `/api/settings/restore`. See [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md).

## 14. Security and Privacy

Memora enforces SSRF and redirect-hop validation, blocks private/link-local IP targets, requires `X-Memora-Token` for Chrome extension, LAN, and foreign-origin requests, and never executes imported code. See [SECURITY.md](SECURITY.md).

## 15. Troubleshooting

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) for port conflicts, Ollama offline states, macOS multi-user shared folder setup (`/Users/Shared/MemoraImports`), and Qdrant reindexing.

## 16. API Documentation

Interactive OpenAPI docs are available locally when running Memora at `http://127.0.0.1:8742/docs`, and endpoints are documented in [docs/API_REFERENCE.md](docs/API_REFERENCE.md).

## 17. Known Limitations

- Audio and video file transcription/transcoding are not yet implemented.
- Mobile LAN capture (`/share`) requires the host Mac to remain awake on the same Wi-Fi network.
- Prebuilt `Memora.app` / `.dmg` binaries are unsigned local builds (right-click -> Open on first launch if Gatekeeper prompts).

## 18. Roadmap

- Local vision-language model image captioning.
- Audio & video transcription support.
- Automated UI screenshot & E2E Playwright test suite in CI.

## 19. License & Acknowledgements

Licensed under the [MIT License](LICENSE). See [LICENSE](LICENSE) for third-party open-source acknowledgements.
