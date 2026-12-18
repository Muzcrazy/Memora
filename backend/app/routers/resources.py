from __future__ import annotations

import shutil
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.models import (
    ActionItem,
    Collection,
    CollectionItem,
    ItemTag,
    SavedItem,
    User,
    UserNote,
)
from app.schemas import (
    ActionItemCreateRequest,
    ActionItemOut,
    ActionItemUpdateRequest,
    ItemUpdateRequest,
    QuickCaptureRequest,
    QuickCaptureResponse,
    SavedItemDetailOut,
    SavedItemSummaryOut,
)
from app.security import UnsafeURLError, normalize_url, validate_public_target
from app.services.pipeline import attach_tag_to_item, process_saved_item, reindex_single_item
from app.services.platform import default_category_for_platform, detect_platform
from app.services.search import hybrid_search_items, search_items, sync_item_fts
from app.services.serializers import serialize_item_detail, serialize_item_summary
from app.services.vector_store import get_vector_store

router = APIRouter(prefix="/api/resources", tags=["resources"])


def get_or_create_local_user(db: Session) -> User:
    user = db.execute(select(User).where(User.username == "local")).scalar_one_or_none()
    if not user:
        user = User(username="local", display_name="Local User")
        db.add(user)
        db.flush()
    return user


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


@router.post("/capture", response_model=QuickCaptureResponse, status_code=201)
async def quick_capture(
    payload: QuickCaptureRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> QuickCaptureResponse:
    try:
        validated_url = validate_public_target(payload.url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    norm_url = normalize_url(validated_url)
    existing = db.execute(
        select(SavedItem)
        .where(SavedItem.normalized_url == norm_url)
        .order_by(SavedItem.created_at.desc())
    ).scalar_one_or_none()

    if existing and not payload.allow_duplicate:
        full_existing = _load_full_item(db, existing.id)
        return QuickCaptureResponse(
            item=serialize_item_detail(db, full_existing or existing),
            duplicate_detected=True,
            existing_item_id=existing.id,
        )

    user = get_or_create_local_user(db)
    platform = detect_platform(validated_url)
    category = default_category_for_platform(platform)

    item = SavedItem(
        user_id=user.id,
        url=validated_url,
        normalized_url=norm_url,
        title=validated_url,
        platform=platform,
        category=category,
        processing_status="pending",
    )
    db.add(item)
    db.flush()

    if payload.note and payload.note.strip():
        db.add(UserNote(item_id=item.id, content=payload.note.strip()))

    for tag in payload.tags:
        if tag.strip():
            attach_tag_to_item(db, item.id, tag.strip(), source="user")

    if payload.collection_id:
        col = db.execute(select(Collection).where(Collection.id == payload.collection_id)).scalar_one_or_none()
        if col:
            db.add(CollectionItem(collection_id=col.id, item_id=item.id))

    db.commit()
    sync_item_fts(db, item.id)

    background_tasks.add_task(process_saved_item, item.id)

    full_item = _load_full_item(db, item.id)
    assert full_item is not None
    return QuickCaptureResponse(
        item=serialize_item_detail(db, full_item),
        duplicate_detected=existing is not None,
        existing_item_id=existing.id if existing else None,
    )


@router.get("/check-duplicate")
def check_duplicate(url: str = Query(...), db: Session = Depends(get_db)) -> dict:
    try:
        validated = validate_public_target(url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    norm = normalize_url(validated)
    existing = db.execute(
        select(SavedItem)
        .where(SavedItem.normalized_url == norm)
        .order_by(SavedItem.created_at.desc())
    ).scalar_one_or_none()
    if not existing:
        return {"duplicate": False, "existing": None}
    return {
        "duplicate": True,
        "existing": {
            "id": existing.id,
            "title": existing.title,
            "url": existing.url,
            "created_at": existing.created_at.isoformat(),
        },
    }


@router.get("", response_model=List[SavedItemSummaryOut])
async def list_resources(
    q: Optional[str] = Query(default=None),
    resource_type: Optional[str] = Query(default=None),
    file_extension: Optional[str] = Query(default=None),
    platform: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    unfinished_only: bool = Query(default=False),
    collection_id: Optional[str] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    sort: str = Query(default="newest"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[SavedItemSummaryOut]:
    if q and q.strip() and sort == "relevance":
        matches = await hybrid_search_items(
            db,
            q=q,
            resource_type=resource_type,
            file_extension=file_extension,
            platform=platform,
            category=category,
            status=status,
            unfinished_only=unfinished_only,
            collection_id=collection_id,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
        )
        out = []
        for m in matches:
            dto = serialize_item_summary(m.item)
            dto.match_reason = ", ".join(m.reasons) if m.reasons else None
            out.append(dto)
        return out

    items = search_items(
        db,
        q=q,
        resource_type=resource_type,
        file_extension=file_extension,
        platform=platform,
        category=category,
        status=status,
        unfinished_only=unfinished_only,
        collection_id=collection_id,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return [serialize_item_summary(it) for it in items]


@router.get("/{item_id}/thumbnail")
def get_resource_thumbnail(item_id: str):
    t_dir = settings.resolved_thumbnails_dir()
    if t_dir.exists():
        for ext, media in [(".png", "image/png"), (".jpg", "image/jpeg"), (".webp", "image/webp"), (".gif", "image/gif"), (".svg", "image/svg+xml")]:
            cand = t_dir / f"{item_id}{ext}"
            if cand.exists():
                return FileResponse(path=cand, media_type=media)
    raise HTTPException(status_code=404, detail="Thumbnail not found")


@router.get("/{item_id}", response_model=SavedItemDetailOut)
def get_resource(item_id: str, db: Session = Depends(get_db)) -> SavedItemDetailOut:
    item = _load_full_item(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Resource not found")
    return serialize_item_detail(db, item)


@router.patch("/{item_id}", response_model=SavedItemDetailOut)
def update_resource(
    item_id: str,
    payload: ItemUpdateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> SavedItemDetailOut:
    item = _load_full_item(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Resource not found")

    if payload.title is not None:
        item.title = payload.title.strip() or item.url
    if payload.category is not None:
        item.category = payload.category.strip() or "uncategorized"
    if payload.is_finished is not None:
        item.is_finished = payload.is_finished
    if payload.is_archived is not None:
        item.is_archived = payload.is_archived

    if payload.user_note is not None:
        if item.notes:
            item.notes[0].content = payload.user_note.strip()
        elif payload.user_note.strip():
            db.add(UserNote(item_id=item.id, content=payload.user_note.strip()))

    if payload.tags is not None:
        db.execute(delete(ItemTag).where(ItemTag.item_id == item.id, ItemTag.source == "user"))
        for t in payload.tags:
            if t.strip():
                attach_tag_to_item(db, item.id, t.strip(), source="user")

    db.commit()
    sync_item_fts(db, item.id)
    background_tasks.add_task(reindex_single_item, item.id)
    refreshed = _load_full_item(db, item.id)
    assert refreshed is not None
    return serialize_item_detail(db, refreshed)


@router.post("/{item_id}/reprocess", response_model=SavedItemDetailOut)
async def reprocess_resource(
    item_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> SavedItemDetailOut:
    item = _load_full_item(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Resource not found")
    item.processing_status = "pending"
    db.commit()
    if item.resource_type == "file":
        from app.services.file_pipeline import process_file_item
        background_tasks.add_task(process_file_item, item.id)
    else:
        background_tasks.add_task(process_saved_item, item.id)
    refreshed = _load_full_item(db, item.id)
    assert refreshed is not None
    return serialize_item_detail(db, refreshed)


@router.delete("/{item_id}", status_code=204)
def delete_resource(item_id: str, db: Session = Depends(get_db)) -> None:
    item = db.execute(select(SavedItem).where(SavedItem.id == item_id)).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Resource not found")
    is_file = item.resource_type == "file"
    db.delete(item)
    db.commit()
    sync_item_fts(db, item_id)
    get_vector_store().delete_item_vectors(item_id)
    if is_file:
        shutil.rmtree(settings.resolved_files_dir() / item_id, ignore_errors=True)
    t_dir = settings.resolved_thumbnails_dir()
    if t_dir.exists():
        for cand in t_dir.glob(f"{item_id}.*"):
            cand.unlink(missing_ok=True)


@router.post("/{item_id}/actions", response_model=ActionItemOut, status_code=201)
def create_action_item(
    item_id: str,
    payload: ActionItemCreateRequest,
    db: Session = Depends(get_db),
) -> ActionItemOut:
    item = db.execute(select(SavedItem).where(SavedItem.id == item_id)).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Resource not found")
    action = ActionItem(item_id=item.id, title=payload.title.strip())
    db.add(action)
    db.commit()
    db.refresh(action)
    return ActionItemOut.model_validate(action)


@router.patch("/{item_id}/actions/{action_id}", response_model=ActionItemOut)
def update_action_item(
    item_id: str,
    action_id: str,
    payload: ActionItemUpdateRequest,
    db: Session = Depends(get_db),
) -> ActionItemOut:
    action = db.execute(
        select(ActionItem).where(ActionItem.id == action_id, ActionItem.item_id == item_id)
    ).scalar_one_or_none()
    if not action:
        raise HTTPException(status_code=404, detail="Action item not found")
    if payload.title is not None:
        action.title = payload.title.strip()
    if payload.is_completed is not None:
        action.is_completed = payload.is_completed
    db.commit()
    db.refresh(action)
    return ActionItemOut.model_validate(action)


@router.delete("/{item_id}/actions/{action_id}", status_code=204)
def delete_action_item(
    item_id: str,
    action_id: str,
    db: Session = Depends(get_db),
) -> None:
    action = db.execute(
        select(ActionItem).where(ActionItem.id == action_id, ActionItem.item_id == item_id)
    ).scalar_one_or_none()
    if not action:
        raise HTTPException(status_code=404, detail="Action item not found")
    db.delete(action)
    db.commit()
