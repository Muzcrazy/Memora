# Ollama Models & Local AI Configuration

Memora integrates with local **Ollama** (`http://127.0.0.1:11434`) via `/api/tags`, `/api/chat`, and `/api/embed`.

## Default Configured Models (`backend/app/config.py`)

- **Primary Chat / Enrichment Model (`MEMORA_OLLAMA_MODEL`):** `qwen2.5:7b-instruct`
- **Embedding Model (`MEMORA_OLLAMA_EMBED_MODEL`):** `nomic-embed-text`

## Setup Commands

```bash
brew install ollama
ollama serve
ollama pull qwen2.5:7b-instruct
ollama pull nomic-embed-text
```

## Optional / Alternative Local Models

You can select any installed Ollama model in **Settings -> AI Model Configuration** (`PATCH /api/settings`). Examples verified in local testing:
- `qwen3:8b` (fast general reasoning)
- `qwen2.5-coder:1.5b` (lightweight, low-RAM machines)
- `qwen3-coder:30b` / `qwen4:35b-a3b` (high-memory Apple Silicon Macs)

> **Hardware Note:** Model download size, RAM/VRAM usage, and inference latency vary significantly by hardware. Smaller models (1.5B–8B) respond much faster on 16 GB Macs, while 30B+ models require 32 GB+ unified memory.

## Automatic Fallback Behavior

1. **Model Resolution:** If `qwen2.5:7b-instruct` is not pulled, Memora automatically selects an available local Qwen/instruct model from `/api/tags` (and falls back to an available local model for `/api/embed` if `nomic-embed-text` is not pulled).
2. **When Ollama is Offline:**
   - **URL & File Capture:** Continues working normally; original URLs, files, personal notes, and extracted text/OCR are saved and indexed in SQLite FTS5. AI enrichment is marked `unavailable`/`pending`.
   - **Memory AI:** Falls back to deterministic SQLite FTS5 (+ Qdrant if indexed) retrieval, listing exact matching saved resources without hallucinating.
