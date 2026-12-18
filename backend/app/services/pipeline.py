from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import session_scope
from app.models import (
    ActionItem,
    AIInsight,
    ExtractedContent,
    ItemRelationship,
    ItemTag,
    ProcessingJob,
    SavedItem,
    Tag,
)
from app.services.extractor import extract_url_metadata
from app.services.ollama_client import generate_resource_insights
from app.services.search import sync_item_fts
from app.services.vector_store import get_vector_store


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_or_create_tag(db: Session, name: str) -> Tag:
    clean = name.strip().lower().replace(" ", "-")[:100]
    existing = db.execute(select(Tag).where(Tag.name == clean)).scalar_one_or_none()
    if existing:
        return existing
    tag = Tag(name=clean)
    db.add(tag)
    db.flush()
    return tag


def attach_tag_to_item(db: Session, item_id: str, tag_name: str, source: str = "user") -> None:
    clean = tag_name.strip().lower().replace(" ", "-")[:100]
    if not clean:
        return
    tag = get_or_create_tag(db, clean)
    exists = db.execute(
        select(ItemTag).where(ItemTag.item_id == item_id, ItemTag.tag_id == tag.id)
    ).scalar_one_or_none()
    if not exists:
        db.add(ItemTag(item_id=item_id, tag_id=tag.id, source=source))


def compute_related_items(db: Session, item: SavedItem) -> None:
    """Find related saved items by shared tags, platform, or category."""
    db.execute(delete(ItemRelationship).where(ItemRelationship.source_item_id == item.id))

    my_tag_ids = {it.tag_id for it in item.item_tags}
    candidates = db.execute(
        select(SavedItem)
        .options(selectinload(SavedItem.item_tags))
        .where(SavedItem.id != item.id)
        .order_by(SavedItem.created_at.desc())
        .limit(100)
    ).scalars().all()

    scored = []
    for cand in candidates:
        score = 0.0
        rel_type = "related"
        cand_tags = {it.tag_id for it in cand.item_tags}
        shared = len(my_tag_ids & cand_tags)
        if shared > 0:
            score += shared * 2.0
            rel_type = "shared-tags"
        if cand.category and cand.category == item.category and item.category != "uncategorized":
            score += 1.0
            if rel_type == "related":
                rel_type = "same-category"
        if cand.platform == item.platform:
            score += 0.5
        if score >= 1.5:
            scored.append((score, rel_type, cand.id))

    scored.sort(key=lambda x: x[0], reverse=True)
    for score, rel_type, target_id in scored[:5]:
        db.add(
            ItemRelationship(
                source_item_id=item.id,
                target_item_id=target_id,
                relationship_type=rel_type,
                score=score,
            )
        )


async def process_saved_item(item_id: str) -> None:
    """Background pipeline: extract metadata + run local Ollama AI insights. Never deletes saved item."""
    with session_scope() as db:
        item = db.execute(
            select(SavedItem)
            .options(selectinload(SavedItem.notes), selectinload(SavedItem.item_tags))
            .where(SavedItem.id == item_id)
        ).scalar_one_or_none()
        if not item:
            return
        item.processing_status = "processing"
        job = ProcessingJob(item_id=item.id, job_type="full_pipeline", status="running", started_at=_utcnow())
        db.add(job)
        db.flush()
        job_id = job.id
        url = item.url
        platform = item.platform
        user_note = "\n".join(n.content for n in item.notes if n.content)
        current_title = item.title

    # Step 1: Safe URL extraction
    extraction = await extract_url_metadata(url, platform)

    with session_scope() as db:
        item = db.execute(select(SavedItem).where(SavedItem.id == item_id)).scalar_one_or_none()
        if not item:
            return

        if extraction.raw_title and (not item.title or item.title == item.url):
            item.title = extraction.raw_title[:500]
        if item.platform == "github" and item.thumbnail_url and "avatars.githubusercontent.com" in item.thumbnail_url.lower():
            item.thumbnail_url = None
        if extraction.thumbnail_bytes:
            t_dir = settings.resolved_thumbnails_dir()
            t_dir.mkdir(parents=True, exist_ok=True)
            t_ext = extraction.thumbnail_ext or ".png"
            t_file = t_dir / f"{item.id}{t_ext}"
            t_file.write_bytes(extraction.thumbnail_bytes)
            item.thumbnail_url = f"/api/resources/{item.id}/thumbnail"
        elif extraction.thumbnail_url and not item.thumbnail_url:
            item.thumbnail_url = extraction.thumbnail_url

        ec = db.execute(select(ExtractedContent).where(ExtractedContent.item_id == item.id)).scalar_one_or_none()
        if not ec:
            ec = ExtractedContent(item_id=item.id)
            db.add(ec)
        ec.raw_title = extraction.raw_title
        ec.description = extraction.description
        ec.main_text = extraction.main_text
        ec.author = extraction.author
        ec.site_name = extraction.site_name
        ec.canonical_url = extraction.canonical_url
        ec.metadata_json = json.dumps(extraction.metadata or {})
        ec.extraction_status = extraction.extraction_status
        ec.error_message = extraction.error_message
        ec.extracted_at = _utcnow()

        # Enrich GitHub topics as tags
        topics = (extraction.metadata or {}).get("topics") or []
        for topic in topics[:5]:
            attach_tag_to_item(db, item.id, str(topic), source="extracted")

        effective_title = item.title or current_title or url
        description_text = extraction.description or ""
        main_text = extraction.main_text or ""

    # Step 2: Ollama AI insights (graceful if offline)
    insight, model_used, ai_error = await generate_resource_insights(
        url=url,
        platform=platform,
        title=effective_title,
        user_note=user_note,
        description=description_text,
        main_text=main_text,
    )

    with session_scope() as db:
        item = db.execute(
            select(SavedItem)
            .options(selectinload(SavedItem.item_tags), selectinload(SavedItem.action_items))
            .where(SavedItem.id == item_id)
        ).scalar_one_or_none()
        if not item:
            return

        ai_rec = db.execute(select(AIInsight).where(AIInsight.item_id == item.id)).scalar_one_or_none()
        if not ai_rec:
            ai_rec = AIInsight(item_id=item.id)
            db.add(ai_rec)

        if insight is not None:
            ai_rec.summary = insight.summary
            ai_rec.inferred_intention = insight.inferred_intention
            ai_rec.categories_json = json.dumps(insight.categories)
            ai_rec.technologies_json = json.dumps(insight.technologies)
            ai_rec.suggested_tags_json = json.dumps(insight.suggested_tags)
            ai_rec.model_used = model_used
            ai_rec.status = "completed"
            ai_rec.error_message = None
            ai_rec.generated_at = _utcnow()

            if insight.categories and item.category in {"uncategorized", "website", "other"}:
                item.category = insight.categories[0][:120]

            for tag_name in insight.suggested_tags[:6]:
                attach_tag_to_item(db, item.id, tag_name, source="ai")

            if not item.action_items and insight.suggested_actions:
                for act in insight.suggested_actions[:3]:
                    clean_act = act.strip()[:300]
                    if clean_act:
                        db.add(ActionItem(item_id=item.id, title=clean_act))
        else:
            ai_rec.model_used = model_used
            ai_rec.status = "unavailable"
            ai_rec.error_message = ai_error
            ai_rec.generated_at = _utcnow()

        # Finalize status
        if extraction.extraction_status == "completed" and insight is not None:
            item.processing_status = "ready"
        elif extraction.extraction_status in {"completed", "partial"} or insight is not None:
            item.processing_status = "partial" if extraction.extraction_status == "partial" or insight is None else "ready"
        else:
            item.processing_status = "partial" if user_note else "failed"

        db.flush()
        compute_related_items(db, item)
        sync_item_fts(db, item.id)

        job = db.execute(select(ProcessingJob).where(ProcessingJob.id == job_id)).scalar_one_or_none()
        if job:
            job.status = "completed"
            job.finished_at = _utcnow()
            job.error_message = ai_error or extraction.error_message

    with session_scope() as db:
        await get_vector_store().index_item(db, item_id)


async def reindex_single_item(item_id: str) -> None:
    """Re-index a single item in Qdrant after user edits."""
    with session_scope() as db:
        await get_vector_store().index_item(db, item_id)
