# Backup & Restore Guide

## Data Locations

All persistent Memora data lives in `~/Library/Application Support/Memora/` (configurable via `MEMORA_DATA_DIR`):
- `memora.db` (+ `-wal` / `-shm`): Primary SQLite database.
- `qdrant/`: Rebuildable Qdrant vector index.
- `files/`: Stored local file imports (`files/<item_id>/<filename>`).
- `thumbnails/`: Cached thumbnails (`thumbnails/<item_id>.<ext>`).
- `settings.json`: Persisted model selections and local `api_token`.

## JSON Export & Restore (Recommended)

### Export
- **UI:** **Settings -> Export Backup**
- **API:**
  ```bash
  curl -o memora-backup.json http://127.0.0.1:8742/api/settings/backup
  ```

### Restore
- **UI:** **Settings -> Restore Backup** and select `memora-backup.json`.
- **API:**
  ```bash
  curl -X POST http://127.0.0.1:8742/api/settings/restore \
    -H "Content-Type: application/json" \
    -d @memora-backup.json
  ```
- Existing items (matched by canonical URL) are skipped without duplication, and FTS5 is updated automatically. After restoring, click **Rebuild Semantic Index** in **Settings** to repopulate Qdrant vectors.

## Consistent SQLite File Backup (Includes WAL)

Because SQLite runs in WAL mode, do **not** copy `memora.db` alone while the server is running. Use SQLite's online backup API:
```bash
python3 -c '
import os, sqlite3
src = sqlite3.connect(os.path.expanduser("~/Library/Application Support/Memora/memora.db"))
dst = sqlite3.connect("memora-snapshot.db")
src.backup(dst)
dst.close(); src.close()
'
```
Also back up `~/Library/Application Support/Memora/files/` to preserve binary file copies.
