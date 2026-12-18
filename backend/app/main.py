from __future__ import annotations

from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import ensure_api_token, ensure_data_dir, settings
from app.database import Base, SessionLocal, engine, ensure_fts5_table
from app.routers import chat, collections, dashboard, files, items_v1, resources, settings as settings_router
from app.routers.resources import get_or_create_local_user


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_data_dir()
    ensure_api_token()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        ensure_fts5_table(db)
        get_or_create_local_user(db)
        db.commit()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^(chrome-extension://.*|http://(127\.0\.0\.1|localhost)(:\d+)?)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _extract_bearer_or_header_token(request: Request) -> str:
    tok = request.headers.get("X-Memora-Token", "").strip()
    if tok:
        return tok
    auth = request.headers.get("Authorization", "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


@app.middleware("http")
async def api_token_auth_middleware(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path != "/api/health" and request.method != "OPTIONS":
        origin = request.headers.get("origin", "").rstrip("/")
        client_host = request.client.host if request.client else "127.0.0.1"
        allowed_local_origins = {
            "http://127.0.0.1:8742",
            "http://localhost:8742",
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        }
        is_foreign_origin = bool(origin) and origin not in allowed_local_origins
        is_remote = client_host not in {"127.0.0.1", "::1", "localhost", "testclient"}
        has_token_header = bool(_extract_bearer_or_header_token(request))

        if is_foreign_origin or is_remote or has_token_header or path == "/api/auth/verify":
            expected = ensure_api_token()
            provided = _extract_bearer_or_header_token(request)
            if not provided or provided != expected:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid or missing Memora API token."},
                )
    return await call_next(request)

app.include_router(dashboard.router)
app.include_router(resources.router)
app.include_router(items_v1.router)
app.include_router(files.router)
app.include_router(collections.router)
app.include_router(chat.router)
app.include_router(settings_router.router)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "app": settings.app_name, "version": settings.app_version}


@app.get("/api/auth/verify")
def verify_auth() -> dict:
    return {"authenticated": True, "app": settings.app_name, "version": settings.app_version}


def _resolve_frontend_dist() -> Path:
    env_dist = os.environ.get("MEMORA_FRONTEND_DIST")
    if env_dist:
        return Path(env_dist).expanduser().resolve()
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cand = Path(meipass) / "frontend" / "dist"
        if cand.exists():
            return cand
    return Path(__file__).resolve().parents[2] / "frontend" / "dist"


# Serve built React PWA when frontend/dist exists (single local URL http://127.0.0.1:8742)
FRONTEND_DIST = _resolve_frontend_dist()
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            if full_path.endswith(".webmanifest"):
                return FileResponse(candidate, media_type="application/manifest+json; charset=utf-8")
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html", media_type="text/html; charset=utf-8")
