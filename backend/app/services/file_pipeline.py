from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database import session_scope
from app.models import (
    ActionItem,
    AIInsight,
    ExtractedContent,
    FileAsset,
    ProcessingJob,
    SavedItem,
)
from app.services.file_extractor import extract_file_content
from app.services.ollama_client import generate_resource_insights
from app.services.pipeline import attach_tag_to_item, compute_related_items
from app.services.search import sync_item_fts
from app.services.vector_store import get_vector_store


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def process_file_item(item_id: str) -> None:
    """Extract text/OCR/thumbnails from stored local file and run optional Ollama AI insights."""
    with session_scope() as db:
        item = db.execute(
            select(SavedItem)
            .options(selectinload(SavedItem.notes), selectinload(SavedItem.file_asset))
            .where(SavedItem.id == item_id)
        ).scalar_one_or_none()
        if not item or not item.file_asset:
            return
        item.processing_status = "processing"
        job = ProcessingJob(item_id=item.id, job_type="file_pipeline", status="running", started_at=_utcnow())
        db.add(job)
        db.flush()
        job_id = job.id
        rel_path = item.file_asset.storage_path
        ext = item.file_asset.file_extension
        user_note = "\n".join(n.content for n in item.notes if n.content)
        platform = item.platform
        orig_filename = item.file_asset.original_filename

    abs_path = settings.resolved_files_dir() / rel_path
    extraction = extract_file_content(abs_path, ext)

    thumb_rel: str | None = None
    if extraction.thumbnail_bytes:
        thumb_path = abs_path.parent / "thumb.png"
        thumb_path.write_bytes(extraction.thumbnail_bytes)
        thumb_rel = str(thumb_path.relative_to(settings.resolved_files_dir()))

    with session_scope() as db:
        item = db.execute(
            select(SavedItem).options(selectinload(SavedItem.file_asset)).where(SavedItem.id == item_id)
        ).scalar_one_or_none()
        if not item or not item.file_asset:
            return

        if extraction.title and (not item.title or item.title == orig_filename):
            item.title = extraction.title[:500]
        if thumb_rel:
            item.file_asset.thumbnail_path = thumb_rel
            item.thumbnail_url = f"/api/files/{item.id}/thumbnail"
        item.file_asset.page_count = extraction.page_count
        item.file_asset.ocr_applied = extraction.ocr_applied
        item.file_asset.metadata_json = json.dumps(extraction.metadata or {})

        ec = db.execute(select(ExtractedContent).where(ExtractedContent.item_id == item.id)).scalar_one_or_none()
        if not ec:
            ec = ExtractedContent(item_id=item.id)
            db.add(ec)
        ec.raw_title = extraction.title
        ec.description = extraction.description
        ec.main_text = extraction.main_text
        ec.site_name = "Local File"
        ec.metadata_json = json.dumps(extraction.metadata or {})
        ec.extraction_status = extraction.extraction_status
        ec.error_message = extraction.error_message
        ec.extracted_at = _utcnow()

        if extraction.metadata.get("language"):
            attach_tag_to_item(db, item.id, str(extraction.metadata["language"]), source="extracted")

        effective_title = item.title or orig_filename
        desc_text = extraction.description or ""
        main_text = extraction.main_text or ""

    insight, model_used, ai_error = await generate_resource_insights(
        url=f"memora-file://{orig_filename}",
        platform=platform,
        title=effective_title,
        user_note=user_note,
        description=desc_text,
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
            for tag_name in insight.suggested_tags[:6]:
                attach_tag_to_item(db, item.id, tag_name, source="ai")
            if not item.action_items and insight.suggested_actions:
                for act in insight.suggested_actions[:3]:
                    if act.strip():
                        db.add(ActionItem(item_id=item.id, title=act.strip()[:300]))
        else:
            ai_rec.model_used = model_used
            ai_rec.status = "unavailable"
            ai_rec.error_message = ai_error
            ai_rec.generated_at = _utcnow()

        item.processing_status = "ready" if (extraction.extraction_status == "completed" and insight is not None) else "partial"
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
