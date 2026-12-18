# Memora API Reference

Base URL: `http://127.0.0.1:8742`  
Interactive Swagger UI: `http://127.0.0.1:8742/docs`

## Authentication
Same-origin requests from `http://127.0.0.1:8742` work automatically. External clients (Chrome extension, LAN mobile devices, foreign `Origin` requests) must pass:
```
X-Memora-Token: <api_token>
```

## Health & Auth
- `GET /api/health` — Backend health and version (`1.0.0`).
- `GET /api/auth/verify` — Verifies `X-Memora-Token` (`200` or `401`).

## Dashboard & Resources
- `GET /api/dashboard` — Totals, recent items, unfinished items, platform breakdown, recent collections, recent jobs.
- `POST /api/resources/capture` — Quick capture a single URL with note, tags, and optional collection.
- `POST /api/v1/items/bulk` — Batch capture multiple URLs with per-item status (`saved`, `duplicate`, `failed`).
- `GET /api/resources/check-duplicate?url=...` — Canonical URL duplicate check.
- `GET /api/resources` — Hybrid/FTS5 search and filter (`q`, `resource_type`, `file_extension`, `platform`, `category`, `status`, `unfinished_only`, `collection_id`, `date_from`, `date_to`, `sort`).
- `GET /api/resources/{item_id}` — Full resource details, notes, extracted content, AI insights, action items, related items, duplicates.
- `PATCH /api/resources/{item_id}` — Update title, category, finished/archived state, personal note, or user tags.
- `POST /api/resources/{item_id}/reprocess` — Re-run extraction, AI enrichment, and vector indexing.
- `DELETE /api/resources/{item_id}` — Delete resource, FTS5 entry, Qdrant vectors, and stored files/thumbnails.
- `GET /api/resources/{item_id}/thumbnail` — Serve cached thumbnail.
- `POST /api/resources/{item_id}/actions`, `PATCH .../actions/{action_id}`, `DELETE .../actions/{action_id}` — Action checklist CRUD.

## Files & Shared Folder
- `POST /api/files/upload` — Multipart upload of one or more files.
- `POST /api/files/inspect-path` — Localhost-only path inspection (`~/...` expansion, permission & duplicate check).
- `POST /api/files/import-path` — Localhost-only import from validated local path.
- `GET /api/files/shared-directory` — Inspect `/Users/Shared/MemoraImports/`.
- `POST /api/files/import-shared` — Import selected files from `/Users/Shared/MemoraImports/`.
- `GET /api/files/{item_id}/download` & `GET /api/files/{item_id}/thumbnail` — Serve original file or generated thumbnail.

## Collections
- `GET /api/collections`, `POST /api/collections`, `GET /api/collections/{id}`, `PATCH /api/collections/{id}`, `DELETE /api/collections/{id}`
- `POST /api/collections/{id}/items`, `DELETE /api/collections/{id}/items/{item_id}`

## Memory AI & Conversations
- `GET /api/chat/conversations` — List saved conversations.
- `DELETE /api/chat/conversations/{id}` — Delete a conversation.
- `POST /api/chat/query` — Send query (supports `conversation_id`, `retrieval_mode`, `context_route`, `context_item_id`, `context_collection_id`, `confirm_action`).

## Settings, Reindex & Backup
- `GET /api/settings`, `PATCH /api/settings`
- `POST /api/settings/rotate-token`
- `POST /api/settings/reindex` — Rebuild Qdrant semantic index from SQLite.
- `GET /api/settings/backup`, `POST /api/settings/restore`
