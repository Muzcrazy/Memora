# Memora Architecture

## Overview

Memora is a single-node, local-first desktop and web application. A FastAPI backend serves both the JSON API (`/api/*`) and the built React + Vite PWA static bundle (`frontend/dist`) on `http://127.0.0.1:8742`.

```mermaid
flowchart TB
    subgraph Clients
        Web["React PWA (Browser / Dock)"]
        Mac["Memora.app (Cocoa + WKWebView + NSOpenPanel)"]
        Ext["Chrome Extension (Manifest V3)"]
        Mob["Mobile PWA (/share)"]
    end

    subgraph Backend["FastAPI Backend (127.0.0.1:8742)"]
        Auth["API Token Auth Middleware"]
        Router["Routers: resources, items_v1, files, collections, chat, dashboard, settings"]
        Intent["Intent Router & NL URL Extractor"]
        Extract["URL / GitHub / File / OCR Extractors"]
        Search["Hybrid Search (FTS5 + Qdrant RRF)"]
    end

    subgraph Storage["~/Library/Application Support/Memora/"]
        DB["memora.db (SQLite WAL + FTS5)"]
        Vec["qdrant/ (Embedded Qdrant Vectors)"]
        Files["files/ & thumbnails/"]
        Cfg["settings.json"]
    end

    Ollama["Local Ollama (127.0.0.1:11434)"]

    Clients --> Auth --> Router
    Router --> Intent --> Search
    Router --> Extract
    Extract --> Ollama
    Search --> DB
    Search --> Vec
    Router --> DB
    Router --> Files
    Router --> Cfg
```

## Storage & Source of Truth

1. **SQLite (`memora.db`):** Primary source of truth with WAL journaling (`PRAGMA journal_mode=WAL`), foreign keys (`PRAGMA foreign_keys=ON`), `busy_timeout=15000`, and an `items_fts` FTS5 virtual table. Schema is managed via Alembic migrations (`backend/alembic/versions/`).
2. **Qdrant (`qdrant/`):** Secondary, rebuildable vector index storing deterministic UUIDv5 points (`uuid5(NAMESPACE_URL, "{item_id}:{vector_type}:{chunk_index}")`) for `resource`, `note`, `ai_summary`, and `chunk` vectors.
3. **Managed File Store (`files/` & `thumbnails/`):** Imported files are copied into `files/<item_id>/<filename>` with SHA-256 deduplication so Memora never depends on the original source path.
