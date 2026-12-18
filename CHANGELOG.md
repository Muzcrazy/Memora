# Changelog

## v1.0.0 — 2026-12-18
### Added
- **Chrome Manifest V3 Extension (`chrome-extension/`):** Save active tab, page title, selected text, personal notes, tags, duplicate detection, right-click context menu capture, and `X-Memora-Token` authentication.
- **Native macOS Desktop App (`Memora.app` & `dist/Memora-1.0.0-macOS.dmg`):** Branded Cocoa/WKWebView app bundle with `.icns` icon, macOS menu bar, Dock support, automatic single-instance backend startup, and clean shutdown.
- **Mobile Capture & LAN Auth:** PWA `share_target` (`GET /share`), `/share` capture page, local API token generation/rotation (`X-Memora-Token`), and `MEMORA_HOST=0.0.0.0` LAN support.
- **Conversational Capture & Vault Management:** Deterministic intent router (`CAPTURE`, `CAPTURE_SINGLE`, `RECALL`, `MANAGE`, `UPDATE`, `DELETE`, `GENERAL`), multi-line URL/description extraction, interactive Bulk Capture Preview UI, `POST /api/v1/items/bulk`, and GFM Markdown rendering in Memory AI.
- **Qdrant Semantic Search & Hybrid Retrieval:** Local persistent Qdrant vector store (`qdrant-client`) with Ollama `/api/embed` integration, Reciprocal Rank Fusion in Memory AI & Vault search, and full index rebuild (`POST /api/settings/reindex`).
