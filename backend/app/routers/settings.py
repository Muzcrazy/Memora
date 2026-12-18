from __future__ import annotations

import json
import socket
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import ensure_api_token, rotate_api_token, save_persisted_overrides, settings
from app.database import get_db
from app.models import (
    ActionItem,
    AIInsight,
    Collection,
    CollectionItem,
    ExtractedContent,
    FileAsset,
    ItemTag,
    SavedItem,
    UserNote,
)
from app.routers.resources import get_or_create_local_user
from app.schemas import SettingsOut, SettingsUpdateRequest
from app.security import normalize_url, validate_url_syntax, UnsafeURLError
from app.services.ollama_client import check_ollama_status
from app.services.pipeline import attach_tag_to_item
from app.services.search import sync_item_fts
from app.services.vector_store import get_vector_store

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _detect_lan_ip() -> str | None:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None


@router.get("", response_model=SettingsOut)
async def get_settings() -> SettingsOut:
    online, models = await check_ollama_status()
    q_status = get_vector_store().get_status()
    return SettingsOut(
        app_version=settings.app_version,
        data_dir=str(settings.data_dir),
        db_path=str(settings.resolved_db_path()),
        ollama_base_url=settings.ollama_base_url,
        ollama_model=settings.ollama_model,
        ollama_embed_model=settings.ollama_embed_model,
        ollama_online=online,
        available_models=models,
        backend_healthy=True,
        qdrant_online=bool(q_status.get("qdrant_online", False)),
        qdrant_path=str(q_status.get("qdrant_path", "")),
        qdrant_vector_count=int(q_status.get("vector_count", 0)),
        api_token=ensure_api_token(),
        lan_ip=_detect_lan_ip(),
    )


@router.post("/rotate-token")
async def rotate_token() -> dict:
    return {"api_token": rotate_api_token()}


@router.post("/reindex")
async def reindex_semantic_index(db: Session = Depends(get_db)) -> dict:
    return await get_vector_store().rebuild_index(db)


@router.patch("", response_model=SettingsOut)
async def update_settings(payload: SettingsUpdateRequest) -> SettingsOut:
    updates = payload.model_dump(exclude_none=True)
    save_persisted_overrides(updates)
    return await get_settings()


@router.get("/backup")
def export_backup(db: Session = Depends(get_db)) -> Response:
    items = db.execute(
        select(SavedItem).options(
            selectinload(SavedItem.notes),
            selectinload(SavedItem.extracted_content),
            selectinload(SavedItem.ai_insights),
            selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
            selectinload(SavedItem.action_items),
            selectinload(SavedItem.file_asset),
        )
    ).scalars().all()

    collections = db.execute(
        select(Collection).options(selectinload(Collection.collection_items))
    ).scalars().all()

    backup_data: Dict[str, Any] = {
        "memora_version": settings.app_version,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "items": [
            {
                "id": it.id,
                "url": it.url,
                "title": it.title,
                "resource_type": it.resource_type,
                "platform": it.platform,
                "category": it.category,
                "thumbnail_url": it.thumbnail_url,
                "processing_status": it.processing_status,
                "is_finished": it.is_finished,
                "is_archived": it.is_archived,
                "created_at": it.created_at.isoformat(),
                "notes": [n.content for n in it.notes],
                "tags": [{"name": t.tag.name, "source": t.source} for t in it.item_tags if t.tag],
                "actions": [{"title": a.title, "is_completed": a.is_completed} for a in it.action_items],
                "extracted": {
                    "raw_title": it.extracted_content.raw_title,
                    "description": it.extracted_content.description,
                    "main_text": it.extracted_content.main_text,
                    "author": it.extracted_content.author,
                    "site_name": it.extracted_content.site_name,
                }
                if it.extracted_content
                else None,
                "ai_insights": {
                    "summary": it.ai_insights.summary,
                    "inferred_intention": it.ai_insights.inferred_intention,
                    "categories_json": it.ai_insights.categories_json,
                    "technologies_json": it.ai_insights.technologies_json,
                    "suggested_tags_json": it.ai_insights.suggested_tags_json,
                    "model_used": it.ai_insights.model_used,
                    "status": it.ai_insights.status,
                }
                if it.ai_insights
                else None,
                "file_asset": {
                    "original_filename": it.file_asset.original_filename,
                    "file_extension": it.file_asset.file_extension,
                    "mime_type": it.file_asset.mime_type,
                    "file_size": it.file_asset.file_size,
                    "sha256_hash": it.file_asset.sha256_hash,
                    "storage_path": it.file_asset.storage_path,
                    "thumbnail_path": it.file_asset.thumbnail_path,
                    "page_count": it.file_asset.page_count,
                    "ocr_applied": it.file_asset.ocr_applied,
                    "metadata_json": it.file_asset.metadata_json,
                }
                if it.file_asset
                else None,
            }
            for it in items
        ],
        "collections": [
            {
                "id": c.id,
                "name": c.name,
                "description": c.description,
                "color": c.color,
                "item_ids": [ci.item_id for ci in c.collection_items],
            }
            for c in collections
        ],
    }

    content = json.dumps(backup_data, indent=2)
    return Response(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="memora-backup.json"'},
    )


@router.post("/restore")
def restore_backup(payload: Dict[str, Any], db: Session = Depends(get_db)) -> dict:
    if "items" not in payload or not isinstance(payload["items"], list):
        raise HTTPException(status_code=400, detail="Invalid Memora backup format.")

    user = get_or_create_local_user(db)
    restored_items = 0
    id_map: Dict[str, str] = {}

    for raw in payload["items"]:
        raw_url = str(raw.get("url", "")).strip()
        res_type = str(raw.get("resource_type") or "url")[:32]
        if res_type != "file":
            try:
                validate_url_syntax(raw_url)
            except UnsafeURLError:
                continue

        norm = raw_url if res_type == "file" else normalize_url(raw_url)
        existing = db.execute(
            select(SavedItem).where(SavedItem.normalized_url == norm)
        ).scalar_one_or_none()
        if existing:
            if raw.get("id"):
                id_map[str(raw["id"])] = existing.id
            continue

        item = SavedItem(
            user_id=user.id,
            url=raw_url,
            normalized_url=norm,
            title=str(raw.get("title") or raw_url)[:500],
            resource_type=res_type,
            platform=str(raw.get("platform") or "other")[:64],
            category=str(raw.get("category") or "uncategorized")[:120],
            thumbnail_url=raw.get("thumbnail_url"),
            processing_status=str(raw.get("processing_status") or "ready")[:32],
            is_finished=bool(raw.get("is_finished", False)),
            is_archived=bool(raw.get("is_archived", False)),
        )
        db.add(item)
        db.flush()
        if raw.get("id"):
            id_map[str(raw["id"])] = item.id

        for note in raw.get("notes") or []:
            if str(note).strip():
                db.add(UserNote(item_id=item.id, content=str(note).strip()))

        for t in raw.get("tags") or []:
            if isinstance(t, dict) and t.get("name"):
                attach_tag_to_item(db, item.id, str(t["name"]), source=str(t.get("source") or "user"))

        for a in raw.get("actions") or []:
            if isinstance(a, dict) and a.get("title"):
                db.add(
                    ActionItem(
                        item_id=item.id,
                        title=str(a["title"])[:300],
                        is_completed=bool(a.get("is_completed", False)),
                    )
                )

        if isinstance(raw.get("extracted"), dict):
            ext = raw["extracted"]
            db.add(
                ExtractedContent(
                    item_id=item.id,
                    raw_title=ext.get("raw_title"),
                    description=ext.get("description"),
                    main_text=ext.get("main_text"),
                    author=ext.get("author"),
                    site_name=ext.get("site_name"),
                    extraction_status="completed",
                )
            )

        if isinstance(raw.get("ai_insights"), dict):
            ai = raw["ai_insights"]
            db.add(
                AIInsight(
                    item_id=item.id,
                    summary=ai.get("summary"),
                    inferred_intention=ai.get("inferred_intention"),
                    categories_json=ai.get("categories_json"),
                    technologies_json=ai.get("technologies_json"),
                    suggested_tags_json=ai.get("suggested_tags_json"),
                    model_used=ai.get("model_used"),
                    status=ai.get("status") or "completed",
                )
            )

        if isinstance(raw.get("file_asset"), dict):
            fa = raw["file_asset"]
            db.add(
                FileAsset(
                    item_id=item.id,
                    original_filename=str(fa.get("original_filename") or "file"),
                    file_extension=str(fa.get("file_extension") or ".txt"),
                    mime_type=str(fa.get("mime_type") or "application/octet-stream"),
                    file_size=int(fa.get("file_size") or 0),
                    sha256_hash=str(fa.get("sha256_hash") or ""),
                    storage_path=str(fa.get("storage_path") or ""),
                    thumbnail_path=fa.get("thumbnail_path"),
                    page_count=fa.get("page_count"),
                    ocr_applied=bool(fa.get("ocr_applied", False)),
                    metadata_json=fa.get("metadata_json"),
                )
            )

        db.flush()
        sync_item_fts(db, item.id)
        restored_items += 1

    restored_collections = 0
    for raw_col in payload.get("collections") or []:
        name = str(raw_col.get("name") or "").strip()
        if not name:
            continue
        col = db.execute(select(Collection).where(Collection.name == name)).scalar_one_or_none()
        if not col:
            col = Collection(
                user_id=user.id,
                name=name[:150],
                description=raw_col.get("description"),
                color=raw_col.get("color") or "#D8A84F",
            )
            db.add(col)
            db.flush()
            restored_collections += 1
        for old_id in raw_col.get("item_ids") or []:
            mapped_id = id_map.get(str(old_id))
            if mapped_id:
                exists = db.execute(
                    select(CollectionItem).where(
                        CollectionItem.collection_id == col.id,
                        CollectionItem.item_id == mapped_id,
                    )
                ).scalar_one_or_none()
                if not exists:
                    db.add(CollectionItem(collection_id=col.id, item_id=mapped_id))

    db.commit()
    return {"restored_items": restored_items, "restored_collections": restored_collections}
