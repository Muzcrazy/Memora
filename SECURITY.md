# Security Policy

## Local-First Privacy Model

Memora is designed to keep all user data local:
- **Primary Database:** SQLite (`memora.db`) stored locally in `~/Library/Application Support/Memora/`.
- **Vector Index:** Embedded local Qdrant (`qdrant/`) stored locally.
- **Files & Thumbnails:** Stored locally under `files/` and `thumbnails/`.
- **AI Inference:** Performed locally via Ollama (`http://127.0.0.1:11434`). Memora never uploads saved resources, notes, or files to external AI services.

## Implemented Protections

- **SSRF & Redirect Protection:** URL extraction validates syntax, blocks `localhost`, private (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), and IPv6 loopback/unique-local addresses, and revalidates every redirect hop (`follow_redirects=False`).
- **API Token Authentication:** External clients (Chrome extension, LAN mobile devices, and non-local `Origin` requests) must provide a valid `X-Memora-Token` generated locally in `settings.json` and rotatable via Settings.
- **Filesystem Safety:** Local path import (`POST /api/files/inspect-path`, `POST /api/files/import-path`, `GET /api/files/shared-directory`) is restricted to localhost callers, rejects directories and unsupported extensions, and never executes imported code or README commands.
- **Upload & Fetch Limits:** External fetches are capped at 2 MB and 12 seconds; file uploads are capped at 50 MB.

## Reporting a Vulnerability

If you discover a security vulnerability in Memora, please open a private security advisory on GitHub or contact the repository maintainer directly rather than posting exploit details publicly.
