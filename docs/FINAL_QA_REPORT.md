# Memora 1.0.0 — Final Comprehensive Release QA Report

**Date:** 2026-12-18  
**Target URL:** `http://127.0.0.1:8742`  
**Production Data Directory:** `~/Library/Application Support/Memora/`  
**Production Database Integrity:** `9` `saved_items` before QA -> `9` `saved_items` after QA (0 records modified or deleted).

---

## Summary Metrics

| Metric | Value |
|---|---|
| **Total Test Cases Recorded** | 24 |
| **Passed (`PASS`)** | 20 |
| **Failed (`FAIL`)** | 0 |
| **Blocked (`BLOCKED`)** | 4 (Live Chrome DevTools UI, Interactive `Memora.app` GUI launch, Physical Android, Physical iOS) |
| **Bugs Fixed During QA** | 1 (Foreign `Origin` CSRF/DNS-rebinding bypass in `api_token_auth_middleware`) |

---

## Detailed Test Matrix

### Phase 1 — Frontend Functional QA
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-FE-01 | TypeScript strict typecheck & Vite production build | 0 TS errors, clean `dist/` bundle | `tsc --noEmit` 0 errors; `vite build` 1,844 modules in `1.99s` | **PASS** | `npm run typecheck && npm run build` |
| QA-FE-02 | Live Chrome browser UI walkthrough (all 7 pages, modals, themes, responsive) | Interactive verification in Chrome | Chrome remote debugging (`DevToolsActivePort`) not enabled on host | **BLOCKED** | Enable `chrome://inspect/#remote-debugging` to run live browser UI automation |

### Phase 2 — Resource Capture QA
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-CAP-01 | Platform detection (GitHub, YouTube, Instagram, LinkedIn, website) | Accurate platform slugs | All 5 platforms matched expected slugs | **PASS** | `test_all_platforms_detection` |
| QA-CAP-02 | URLs with query params, fragments, duplicates, and failed extraction | Original URL & personal note preserved; resource not deleted on failure | Item persisted with original note; duplicate detected | **PASS** | `test_quick_capture_and_persistence_when_extraction_fails` |
| QA-CAP-03 | Bulk capture with duplicate + invalid/SSRF URL (partial failure) | Valid items saved, duplicate reported, invalid item fails without rolling back batch | `saved=1, duplicates=1, failed=1` | **PASS** | `test_six_url_conversational_capture_and_bulk_commit_and_retrieval` |

### Phase 3 — Memory AI QA
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-AI-01 | Exact keyword retrieval & semantic retrieval without shared words | Retrieves matching resource with `match_reason` | Retrieved `"containerization"` resource for `"docker kubernetes"` query | **PASS** | `test_qdrant_semantic_dedup_delete_rebuild_and_persistence` |
| QA-AI-02 | Six-URL conversational capture (including exact real-world prompt) | Deterministic `CAPTURE` intent, 6 preview items with preserved notes | `payload.type == "capture_preview"`, 6 items, exact notes | **PASS** | `test_exact_real_world_failed_message_produces_capture_preview` |
| QA-AI-03 | Explicit recall & general questions containing URLs | Never creates resources | Vault item count unchanged | **PASS** | `test_recall_and_general_never_create_resources` |
| QA-AI-04 | Collection creation, Qdrant unavailable & Ollama offline fallbacks | Graceful fallback without errors | Collection created; search/capture succeeded offline | **PASS** | `test_qdrant_unavailable_and_management_actions`, `test_ollama_unavailable_graceful_fallback` |

### Phase 4 — Chrome Extension QA
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-EXT-01 | Extension origin (`chrome-extension://...`) auth enforcement & token rotation | `401` without token, `201` with valid `X-Memora-Token`, old token invalidated after rotation | Verified `401` -> `201` -> rotate -> `401`/`200` | **PASS** | `test_chrome_extension_authentication_and_rotation` |
| QA-EXT-02 | Unpacked extension popup & right-click context menu in fresh Chrome profile | Live click & notification verification | Chrome UI automation unavailable (`DevToolsActivePort` missing) | **BLOCKED** | Load unpacked `chrome-extension/` manually in `chrome://extensions` |

### Phase 5 — macOS Application QA
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-MAC-01 | Mount `dist/Memora-1.0.0-macOS.dmg` & verify `Memora.app` bundle | Valid APFS DMG, arm64 Mach-O binary, `Memora.icns` | Verified `Mach-O 64-bit executable arm64` + `Memora.icns` (44,175 B), clean detach | **PASS** | `hdiutil attach` / `file` / `hdiutil detach` |
| QA-MAC-02 | LaunchAgent background service health & auth | `/api/health` 200, `/api/auth/verify` 401/200 | Verified against live `127.0.0.1:8742` | **PASS** | `launchctl kickstart` + live HTTP check |
| QA-MAC-03 | Interactive `Memora.app` GUI launch, Dock reopen, Gatekeeper, OS reboot | Window opens, Dock reopen works, clean quit | Headless session cannot click Dock/GUI windows or reboot macOS | **BLOCKED** | Drag `Memora.app` from DMG to `/Applications` and launch |

### Phase 6 — Mobile QA
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-MOB-01 | PWA manifest `share_target` & `/share` route build | Valid `manifest.webmanifest` & `ShareCapturePage` compiled | Compiled cleanly in Vite production build | **PASS** | `frontend/dist/manifest.webmanifest` + `npm run build` |
| QA-MOB-02 | Physical Android / iOS LAN PWA install & share sheet | Share link from phone over Wi-Fi to Mac | No physical Android/iOS devices connected to session | **BLOCKED** | Requires Mac awake on same Wi-Fi with `MEMORA_HOST=0.0.0.0` |

### Phase 7 — Security Audit
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-SEC-01 | SSRF & private IP blocking (`localhost`, `127.0.0.1`, `169.254.169.254`, `10.x`, `192.168.x`, `::1`, `file://`) | `UnsafeURLError` raised for all restricted targets | All blocked; public URLs normalized | **PASS** | `test_blocks_localhost_and_private_ips`, `test_allows_public_urls_and_normalizes` |
| QA-SEC-02 | Foreign `Origin` CSRF/DNS-rebinding protection | `Origin: https://evil.example.com` without token returns `401` | Fixed `api_token_auth_middleware` to require `X-Memora-Token` for any non-local `Origin`; verified `401` | **PASS** | Bug fixed in `backend/app/main.py`; tested in `test_v1_release_qa.py` |
| QA-SEC-03 | API token verification & rotation | Invalid/missing token returns `401`; valid token returns `200` | Verified on both `TestClient` and live `127.0.0.1:8742` | **PASS** | `test_chrome_extension_authentication_and_rotation` + live curl |

### Phase 8 — Database & Recovery
| ID | Description | Expected Outcome | Actual Outcome | Status | Evidence / Notes |
|---|---|---|---|---|---|
| QA-DB-01 | Production DB migration/startup in isolated directory | Existing 9 items preserved after server boot | `MIGRATION_PRESERVED_ITEMS: 9`, startup `1223.7 ms` | **PASS** | `sqlite3.Connection.backup()` + isolated `uvicorn` boot |
| QA-DB-02 | Backup export & restore round-trip | JSON export & restore preserves/adds items without duplicates | Restored synthetic item cleanly | **PASS** | `test_backup_export_and_restore_roundtrip` |
| QA-DB-03 | Qdrant restart persistence, dedup, deletion, & full rebuild | Vectors survive close/reopen, zero duplicates, clean delete, rebuild succeeds | Verified in isolated Qdrant store | **PASS** | `test_qdrant_semantic_dedup_delete_rebuild_and_persistence` |

### Phase 9 — Performance (1,000 Synthetic Resources, Isolated DB)
| ID | Measurement | Measured Result | Status |
|---|---|---|---|
| QA-PERF-01 | Isolated 1,000-resource restore + FTS5 index | `2.39 s` | **PASS** |
| QA-PERF-02 | Dashboard load (`GET /api/dashboard`) | `13.3 ms` | **PASS** |
| QA-PERF-03 | Vault FTS5 search (`GET /api/resources?q=cursor&limit=50`) | `23.4 ms` (50 hits) | **PASS** |
| QA-PERF-04 | Single capture (`POST /api/resources/capture`) | `17.5 ms` | **PASS** |
| QA-PERF-05 | Memory AI query (`POST /api/chat/query`, Ollama offline) | `70.8 ms` (6 sources) | **PASS** |
| QA-PERF-06 | Backup export (1,001 items) | `98.2 ms` (`671,913 bytes`) | **PASS** |
| QA-PERF-07 | Backend RSS memory usage (1,000 items) | `150.8 MB` | **PASS** |

---

## Bugs Fixed During QA
1. **Foreign-Origin Request Hardening ([main.py](file:///Users/work2/.gemini/antigravity/scratch/memora/backend/app/main.py)):** Updated `api_token_auth_middleware` so any request carrying a non-local `Origin` header (not `127.0.0.1` / `localhost` on ports `8742` or `5173`) is rejected with `401` unless a valid `X-Memora-Token` is provided.

## Remaining Limitations
1. **Manual GUI / Device Checks Still Recommended:** Live Chrome DevTools UI walkthrough, fresh Chrome profile extension UI click-through, `Memora.app` GUI/Dock/Gatekeeper launch, macOS reboot auto-start, and physical Android/iOS LAN share-sheet testing were `BLOCKED` in this headless environment.
2. **Large-Batch Async Enrichment:** Queuing 1,000+ URLs simultaneously via `POST /api/v1/items/bulk` runs background extraction + Ollama LLM calls on the shared asyncio event loop; for normal batches (1–20 URLs) this is fast, while 1,000-item bulk imports are best done via `POST /api/settings/restore`.
3. **Unsigned macOS Bundle:** `Memora.app` and `Memora-1.0.0-macOS.dmg` are unsigned local builds (right-click -> Open on first launch if Gatekeeper prompts).
