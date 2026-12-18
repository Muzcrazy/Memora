from __future__ import annotations

import json
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Collection, ItemRelationship, SavedItem
from app.schemas import (
    ActionItemOut,
    AIInsightOut,
    CollectionOut,
    CollectionRefOut,
    ExtractedContentOut,
    FileAssetOut,
    RelatedItemOut,
    SavedItemDetailOut,
    SavedItemSummaryOut,
    TagOut,
    UserNoteOut,
)


def _safe_json_list(raw: str | None) -> List[str]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return [str(x) for x in val] if isinstance(val, list) else []
    except Exception:
        return []


def _safe_json_dict(raw: str | None) -> dict:
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except Exception:
        return {}


def serialize_item_summary(item: SavedItem) -> SavedItemSummaryOut:
    primary_note = item.notes[0].content if item.notes else ""
    ai_summary = item.ai_insights.summary if item.ai_insights else None
    ai_intention = item.ai_insights.inferred_intention if item.ai_insights else None
    technologies = _safe_json_list(item.ai_insights.technologies_json if item.ai_insights else None)
    tags = [
        TagOut(id=it.tag.id, name=it.tag.name, source=it.source)
        for it in item.item_tags
        if it.tag
    ]
    collections = [
        CollectionRefOut(id=ci.collection.id, name=ci.collection.name, color=ci.collection.color)
        for ci in item.collection_items
        if ci.collection
    ]
    file_asset_out = None
    if item.file_asset:
        fa = item.file_asset
        file_asset_out = FileAssetOut(
            id=fa.id,
            original_filename=fa.original_filename,
            file_extension=fa.file_extension,
            mime_type=fa.mime_type,
            file_size=fa.file_size,
            sha256_hash=fa.sha256_hash,
            has_thumbnail=bool(fa.thumbnail_path),
            page_count=fa.page_count,
            ocr_applied=fa.ocr_applied,
            original_source_path=fa.original_source_path,
            metadata=_safe_json_dict(fa.metadata_json),
            created_at=fa.created_at,
        )
    thumb_url = item.thumbnail_url
    if item.platform == "github" and thumb_url:
        low_thumb = thumb_url.lower()
        if any(bad in low_thumb for bad in ("avatars.githubusercontent.com", "gravatar.com", "contrib.rocks")):
            thumb_url = None

    return SavedItemSummaryOut(
        id=item.id,
        url=item.url,
        normalized_url=item.normalized_url,
        title=item.title or item.url,
        resource_type=getattr(item, "resource_type", "url") or "url",
        platform=item.platform,
        category=item.category,
        thumbnail_url=thumb_url,
        processing_status=item.processing_status,
        is_finished=item.is_finished,
        is_archived=item.is_archived,
        created_at=item.created_at,
        updated_at=item.updated_at,
        user_note=primary_note,
        ai_summary=ai_summary,
        ai_intention=ai_intention,
        tags=tags,
        technologies=technologies,
        collections=collections,
        file_asset=file_asset_out,
    )


def serialize_item_detail(db: Session, item: SavedItem) -> SavedItemDetailOut:
    base = serialize_item_summary(item)
    extracted_out = None
    if item.extracted_content:
        ec = item.extracted_content
        extracted_out = ExtractedContentOut(
            raw_title=ec.raw_title,
            description=ec.description,
            main_text=ec.main_text,
            author=ec.author,
            site_name=ec.site_name,
            canonical_url=ec.canonical_url,
            metadata=_safe_json_dict(ec.metadata_json),
            extraction_status=ec.extraction_status,
            error_message=ec.error_message,
            extracted_at=ec.extracted_at,
        )

    ai_out = None
    if item.ai_insights:
        ai = item.ai_insights
        ai_out = AIInsightOut(
            summary=ai.summary,
            inferred_intention=ai.inferred_intention,
            categories=_safe_json_list(ai.categories_json),
            technologies=_safe_json_list(ai.technologies_json),
            suggested_tags=_safe_json_list(ai.suggested_tags_json),
            model_used=ai.model_used,
            status=ai.status,
            error_message=ai.error_message,
            generated_at=ai.generated_at,
        )

    rels = db.execute(
        select(ItemRelationship, SavedItem)
        .join(SavedItem, SavedItem.id == ItemRelationship.target_item_id)
        .where(ItemRelationship.source_item_id == item.id)
        .order_by(ItemRelationship.score.desc())
        .limit(6)
    ).all()
    related_items = [
        RelatedItemOut(
            id=target.id,
            title=target.title or target.url,
            url=target.url,
            platform=target.platform,
            category=target.category,
            relationship_type=rel.relationship_type,
            score=rel.score,
        )
        for rel, target in rels
    ]

    dups = db.execute(
        select(SavedItem)
        .where(SavedItem.normalized_url == item.normalized_url, SavedItem.id != item.id)
        .order_by(SavedItem.created_at.desc())
    ).scalars().all()

    return SavedItemDetailOut(
        **base.model_dump(),
        notes=[UserNoteOut.model_validate(n) for n in item.notes],
        extracted_content=extracted_out,
        ai_insights=ai_out,
        action_items=[ActionItemOut.model_validate(a) for a in item.action_items],
        related_items=related_items,
        duplicate_items=[serialize_item_summary(d) for d in dups],
    )


def serialize_collection(col: Collection, include_items: bool = False) -> CollectionOut:
    items = [serialize_item_summary(ci.item) for ci in col.collection_items if ci.item] if include_items else []
    return CollectionOut(
        id=col.id,
        name=col.name,
        description=col.description,
        color=col.color,
        item_count=len(col.collection_items),
        created_at=col.created_at,
        updated_at=col.updated_at,
        items=items,
    )
