from __future__ import annotations

from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Collection, CollectionItem, SavedItem, UserNote
from app.routers.resources import get_or_create_local_user
from app.schemas import BulkCaptureRequest, BulkCaptureResponse, BulkItemResultOut
from app.security import UnsafeURLError, normalize_url, validate_public_target
from app.services.pipeline import attach_tag_to_item, process_saved_item
from app.services.platform import default_category_for_platform, detect_platform
from app.services.search import sync_item_fts

router = APIRouter(prefix="/api/v1/items", tags=["items-v1"])


@router.post("/bulk", response_model=BulkCaptureResponse, status_code=201)
async def bulk_capture_items(
    payload: BulkCaptureRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> BulkCaptureResponse:
    user = get_or_create_local_user(db)
    results: List[BulkItemResultOut] = []
    saved_ids: List[str] = []
    saved_count = 0
    dup_count = 0
    failed_count = 0
    seen_in_batch: dict[str, str] = {}

    for entry in payload.items:
        raw_url = (entry.url or "").strip()
        try:
            validated_url = validate_public_target(raw_url)
        except UnsafeURLError as exc:
            failed_count += 1
            results.append(
                BulkItemResultOut(
                    url=raw_url,
                    status="failed",
                    item_id=None,
                    error=str(exc),
                )
            )
            continue

        norm_url = normalize_url(validated_url)

        if norm_url in seen_in_batch:
            dup_count += 1
            results.append(
                BulkItemResultOut(
                    url=validated_url,
                    status="duplicate",
                    item_id=seen_in_batch[norm_url],
                    error="Duplicate URL within the same batch",
                )
            )
            continue

        existing = db.execute(
            select(SavedItem)
            .where(SavedItem.normalized_url == norm_url)
            .order_by(SavedItem.created_at.desc())
        ).scalar_one_or_none()

        if existing:
            dup_count += 1
            seen_in_batch[norm_url] = existing.id
            results.append(
                BulkItemResultOut(
                    url=validated_url,
                    status="duplicate",
                    item_id=existing.id,
                    title=existing.title,
                    error=None,
                )
            )
            continue

        try:
            with db.begin_nested():
                platform = detect_platform(validated_url)
                category = (entry.category or "").strip() or default_category_for_platform(platform)
                title = (entry.title or "").strip() or validated_url

                item = SavedItem(
                    user_id=user.id,
                    url=validated_url,
                    normalized_url=norm_url,
                    title=title[:500],
                    platform=platform,
                    category=category[:120],
                    processing_status="pending",
                )
                db.add(item)
                db.flush()

                if entry.note and entry.note.strip():
                    db.add(UserNote(item_id=item.id, content=entry.note.strip()))

                for tag in entry.tags:
                    if tag and tag.strip():
                        attach_tag_to_item(db, item.id, tag.strip(), source="user")

                for col_id in entry.collection_ids:
                    if not col_id:
                        continue
                    col = db.execute(select(Collection).where(Collection.id == col_id)).scalar_one_or_none()
                    if col:
                        db.add(CollectionItem(collection_id=col.id, item_id=item.id))

                seen_in_batch[norm_url] = item.id
                saved_ids.append(item.id)
                saved_count += 1
                results.append(
                    BulkItemResultOut(
                        url=validated_url,
                        status="saved",
                        item_id=item.id,
                        title=item.title,
                        error=None,
                    )
                )
        except Exception as exc:
            failed_count += 1
            results.append(
                BulkItemResultOut(
                    url=validated_url,
                    status="failed",
                    item_id=None,
                    error=str(exc),
                )
            )

    db.commit()

    for sid in saved_ids:
        sync_item_fts(db, sid)
        background_tasks.add_task(process_saved_item, sid)

    return BulkCaptureResponse(
        total=len(payload.items),
        saved=saved_count,
        duplicates=dup_count,
        failed=failed_count,
        results=results,
    )
