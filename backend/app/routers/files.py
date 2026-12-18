from __future__ import annotations

import hashlib
import mimetypes
import os
import re
import shutil
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.models import Collection, CollectionItem, FileAsset, ItemTag, SavedItem, UserNote
from app.routers.resources import get_or_create_local_user
from app.schemas import SavedItemDetailOut
from app.services.file_extractor import classify_file_platform_and_category, is_supported_extension
from app.services.file_pipeline import process_file_item
from app.services.pipeline import attach_tag_to_item
from app.services.search import sync_item_fts
from app.services.serializers import serialize_item_detail

router = APIRouter(prefix="/api/files", tags=["files"])


def _safe_filename(name: str) -> str:
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._\- ]+", "_", base).strip()
    return cleaned or "file"


def _load_full_item(db: Session, item_id: str) -> Optional[SavedItem]:
    return db.execute(
        select(SavedItem)
        .options(
            selectinload(SavedItem.notes),
            selectinload(SavedItem.extracted_content),
            selectinload(SavedItem.ai_insights),
            selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
            selectinload(SavedItem.collection_items).selectinload(CollectionItem.collection),
            selectinload(SavedItem.action_items),
            selectinload(SavedItem.file_asset),
        )
        .where(SavedItem.id == item_id)
    ).scalar_one_or_none()


def _store_bytes_as_file_item(
    db: Session,
    *,
    raw_bytes: bytes,
    filename: str,
    mime_type: str,
    note: str,
    tags: List[str],
    collection_id: Optional[str],
    allow_duplicate: bool,
    original_source_path: Optional[str] = None,
) -> tuple[SavedItem, bool]:
    ext = Path(filename).suffix.lower()
    if not ext or not is_supported_extension(ext):
        raise HTTPException(status_code=415, detail=f"Unsupported file format: {ext or '(none)'}")

    if len(raw_bytes) > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(status_code=413, detail=f"File exceeds maximum size of {max_mb} MB.")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    existing_asset = db.execute(
        select(FileAsset).where(FileAsset.sha256_hash == sha256)
    ).scalar_one_or_none()

    if existing_asset and not allow_duplicate:
        existing_item = _load_full_item(db, existing_asset.item_id)
        if existing_item:
            return existing_item, True

    user = get_or_create_local_user(db)
    platform, category = classify_file_platform_and_category(ext)
    safe_name = _safe_filename(filename)

    item = SavedItem(
        user_id=user.id,
        url=f"memora-file://{sha256[:12]}/{safe_name}",
        normalized_url=f"memora-file://{sha256}/{safe_name}",
        title=safe_name,
        resource_type="file",
        platform=platform,
        category=category,
        processing_status="pending",
    )
    db.add(item)
    db.flush()

    files_root = settings.resolved_files_dir()
    item_dir = files_root / item.id
    item_dir.mkdir(parents=True, exist_ok=True)
    dest_path = item_dir / safe_name

    try:
        dest_path.write_bytes(raw_bytes)
    except Exception as exc:
        shutil.rmtree(item_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Failed to store file: {exc}") from exc

    asset = FileAsset(
        item_id=item.id,
        original_filename=safe_name,
        file_extension=ext,
        mime_type=mime_type or mimetypes.guess_type(safe_name)[0] or "application/octet-stream",
        file_size=len(raw_bytes),
        sha256_hash=sha256,
        storage_path=str(dest_path.relative_to(files_root)),
        original_source_path=original_source_path,
    )
    db.add(asset)

    if note and note.strip():
        db.add(UserNote(item_id=item.id, content=note.strip()))

    for t in tags:
        if t.strip():
            attach_tag_to_item(db, item.id, t.strip(), source="user")

    if collection_id:
        col = db.execute(select(Collection).where(Collection.id == collection_id)).scalar_one_or_none()
        if col:
            db.add(CollectionItem(collection_id=col.id, item_id=item.id))

    db.commit()
    sync_item_fts(db, item.id)
    loaded = _load_full_item(db, item.id)
    assert loaded is not None
    return loaded, existing_asset is not None


@router.post("/upload")
async def upload_files(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    note: str = Form(default=""),
    tags: str = Form(default=""),
    collection_id: Optional[str] = Form(default=None),
    allow_duplicate: bool = Form(default=True),
    db: Session = Depends(get_db),
) -> dict:
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
    results = []

    for upload in files:
        raw_bytes = await upload.read(settings.max_upload_bytes + 1)
        if len(raw_bytes) > settings.max_upload_bytes:
            max_mb = settings.max_upload_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail=f"{upload.filename or 'File'} exceeds maximum size of {max_mb} MB.",
            )

        item, dup = _store_bytes_as_file_item(
            db,
            raw_bytes=raw_bytes,
            filename=upload.filename or "uploaded_file.txt",
            mime_type=upload.content_type or "application/octet-stream",
            note=note,
            tags=tag_list,
            collection_id=collection_id or None,
            allow_duplicate=allow_duplicate,
        )
        if not (dup and not allow_duplicate):
            background_tasks.add_task(process_file_item, item.id)
        results.append({"item": serialize_item_detail(db, item), "duplicate_detected": dup})

    return {"uploaded": len(results), "results": results}


class LocalPathRequest(BaseModel):
    path: str
    note: str = ""
    tags: List[str] = []
    collection_id: Optional[str] = None
    allow_duplicate: bool = True


def _assert_local_desktop_caller(request: Request) -> None:
    client_host = request.client.host if request.client else "127.0.0.1"
    if client_host not in {"127.0.0.1", "::1", "localhost", "testclient"}:
        raise HTTPException(status_code=403, detail="Local path import is only permitted from the local Mac.")


def _resolve_and_validate_local_path(raw_path: str) -> Path:
    cleaned = (raw_path or "").strip().strip('"').strip("'")
    if not cleaned:
        raise HTTPException(status_code=400, detail="File path is required.")
    try:
        resolved = Path(cleaned).expanduser().resolve()
        if not resolved.exists():
            raise HTTPException(status_code=404, detail=f"File not found: {resolved}")
        if resolved.is_dir():
            raise HTTPException(status_code=400, detail="Directories are not supported; select individual files.")
        if not os.access(resolved, os.R_OK):
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied reading '{resolved}'. Use Upload / Drag & Drop instead.",
            )
        ext = resolved.suffix.lower()
        if not ext or not is_supported_extension(ext):
            raise HTTPException(status_code=415, detail=f"Unsupported file format: {ext or '(none)'}")
        size = resolved.stat().st_size
    except HTTPException:
        raise
    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=f"Permission denied accessing '{cleaned}'. Memora cannot read that folder — use Upload / Drag & Drop instead.",
        ) from exc
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Cannot access path '{cleaned}': {exc}") from exc

    if size > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(status_code=413, detail=f"File exceeds maximum size of {max_mb} MB.")
    return resolved


@router.post("/inspect-path")
def inspect_local_path(
    payload: LocalPathRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict:
    _assert_local_desktop_caller(request)
    resolved = _resolve_and_validate_local_path(payload.path)
    try:
        raw_bytes = resolved.read_bytes()
    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=f"Permission denied reading '{resolved}'. Use Upload / Drag & Drop instead.",
        ) from exc
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {exc}") from exc
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    existing = db.execute(select(FileAsset).where(FileAsset.sha256_hash == sha256)).scalar_one_or_none()
    platform, category = classify_file_platform_and_category(resolved.suffix.lower())
    return {
        "resolved_path": str(resolved),
        "filename": resolved.name,
        "extension": resolved.suffix.lower(),
        "file_size": len(raw_bytes),
        "sha256_hash": sha256,
        "platform": platform,
        "category": category,
        "duplicate": existing is not None,
        "existing_item_id": existing.item_id if existing else None,
    }


@router.post("/import-path", response_model=SavedItemDetailOut, status_code=201)
async def import_local_path(
    payload: LocalPathRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> SavedItemDetailOut:
    _assert_local_desktop_caller(request)
    resolved = _resolve_and_validate_local_path(payload.path)
    try:
        raw_bytes = resolved.read_bytes()
    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=f"Permission denied reading '{resolved}'. Use Upload / Drag & Drop instead.",
        ) from exc
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Failed to read file: {exc}") from exc
    mime_type = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"

    item, dup = _store_bytes_as_file_item(
        db,
        raw_bytes=raw_bytes,
        filename=resolved.name,
        mime_type=mime_type,
        note=payload.note,
        tags=payload.tags,
        collection_id=payload.collection_id or None,
        allow_duplicate=payload.allow_duplicate,
        original_source_path=str(resolved),
    )
    if not (dup and not payload.allow_duplicate):
        background_tasks.add_task(process_file_item, item.id)
    return serialize_item_detail(db, item)


class SharedImportBatchRequest(BaseModel):
    filenames: List[str]
    note: str = ""
    tags: List[str] = []
    collection_id: Optional[str] = None
    allow_duplicate: bool = True


@router.get("/shared-directory")
def inspect_shared_directory(request: Request, db: Session = Depends(get_db)) -> dict:
    _assert_local_desktop_caller(request)
    sdir = settings.shared_import_dir.expanduser()
    exists = sdir.exists() and sdir.is_dir()
    readable = bool(exists and os.access(sdir, os.R_OK))
    writable = bool(exists and os.access(sdir, os.W_OK))
    files_out = []

    if readable:
        try:
            for entry in sorted(sdir.iterdir(), key=lambda p: p.name.lower()):
                if not entry.is_file() or entry.name.startswith("."):
                    continue
                ext = entry.suffix.lower()
                if not ext or not is_supported_extension(ext):
                    continue
                try:
                    stat = entry.stat()
                    if stat.st_size > settings.max_upload_bytes or not os.access(entry, os.R_OK):
                        continue
                    sha256 = hashlib.sha256(entry.read_bytes()).hexdigest()
                    dup = db.execute(select(FileAsset).where(FileAsset.sha256_hash == sha256)).scalar_one_or_none()
                    platform, category = classify_file_platform_and_category(ext)
                    files_out.append(
                        {
                            "filename": entry.name,
                            "extension": ext,
                            "file_size": stat.st_size,
                            "platform": platform,
                            "category": category,
                            "duplicate": dup is not None,
                        }
                    )
                except (PermissionError, OSError):
                    continue
        except (PermissionError, OSError):
            readable = False

    return {
        "path": str(sdir),
        "exists": exists,
        "readable": readable,
        "writable": writable,
        "files": files_out,
    }


@router.post("/import-shared")
async def import_from_shared_directory(
    payload: SharedImportBatchRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    _assert_local_desktop_caller(request)
    sdir = settings.shared_import_dir.expanduser().resolve()
    if not sdir.exists() or not sdir.is_dir() or not os.access(sdir, os.R_OK):
        raise HTTPException(
            status_code=404,
            detail=f"Shared import directory '{sdir}' does not exist or is not readable.",
        )

    imported = []
    for fname in payload.filenames:
        candidate = (sdir / Path(fname).name).resolve()
        if candidate.parent != sdir:
            raise HTTPException(status_code=400, detail="Invalid filename for shared directory.")
        resolved = _resolve_and_validate_local_path(str(candidate))
        raw_bytes = resolved.read_bytes()
        mime_type = mimetypes.guess_type(resolved.name)[0] or "application/octet-stream"
        item, dup = _store_bytes_as_file_item(
            db,
            raw_bytes=raw_bytes,
            filename=resolved.name,
            mime_type=mime_type,
            note=payload.note,
            tags=payload.tags,
            collection_id=payload.collection_id or None,
            allow_duplicate=payload.allow_duplicate,
            original_source_path=str(resolved),
        )
        if not (dup and not payload.allow_duplicate):
            background_tasks.add_task(process_file_item, item.id)
        imported.append({"item": serialize_item_detail(db, item), "duplicate_detected": dup})

    return {"imported": len(imported), "results": imported}


@router.get("/{item_id}/download")
def download_file(item_id: str, inline: bool = True, db: Session = Depends(get_db)):
    asset = db.execute(select(FileAsset).where(FileAsset.item_id == item_id)).scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=404, detail="File asset not found")
    file_path = settings.resolved_files_dir() / asset.storage_path
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored file missing from disk")
    disposition = "inline" if inline else "attachment"
    return FileResponse(
        path=file_path,
        media_type=asset.mime_type,
        filename=asset.original_filename,
        headers={"Content-Disposition": f'{disposition}; filename="{asset.original_filename}"'},
    )


@router.get("/{item_id}/thumbnail")
def get_file_thumbnail(item_id: str, db: Session = Depends(get_db)):
    asset = db.execute(select(FileAsset).where(FileAsset.item_id == item_id)).scalar_one_or_none()
    if not asset or not asset.thumbnail_path:
        raise HTTPException(status_code=404, detail="Thumbnail not found")
    thumb_path = settings.resolved_files_dir() / asset.thumbnail_path
    if not thumb_path.exists():
        raise HTTPException(status_code=404, detail="Thumbnail missing from disk")
    return FileResponse(path=thumb_path, media_type="image/png")
