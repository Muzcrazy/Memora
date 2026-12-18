from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Collection, CollectionItem, ItemTag, ProcessingJob, SavedItem
from app.schemas import DashboardOut
from app.services.serializers import serialize_collection, serialize_item_summary

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    total_resources = db.execute(select(func.count(SavedItem.id))).scalar_one()
    unfinished_count = db.execute(
        select(func.count(SavedItem.id)).where(SavedItem.is_finished == False)  # noqa: E712
    ).scalar_one()
    ready_count = db.execute(
        select(func.count(SavedItem.id)).where(SavedItem.processing_status == "ready")
    ).scalar_one()
    collections_count = db.execute(select(func.count(Collection.id))).scalar_one()

    platform_rows = db.execute(
        select(SavedItem.platform, func.count(SavedItem.id)).group_by(SavedItem.platform)
    ).all()
    platform_breakdown = {row[0]: row[1] for row in platform_rows}

    recent_items = db.execute(
        select(SavedItem)
        .options(
            selectinload(SavedItem.notes),
            selectinload(SavedItem.ai_insights),
            selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
            selectinload(SavedItem.collection_items).selectinload(CollectionItem.collection),
        )
        .order_by(SavedItem.created_at.desc())
        .limit(6)
    ).scalars().all()

    unfinished_items = db.execute(
        select(SavedItem)
        .options(
            selectinload(SavedItem.notes),
            selectinload(SavedItem.ai_insights),
            selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
            selectinload(SavedItem.collection_items).selectinload(CollectionItem.collection),
        )
        .where(SavedItem.is_finished == False)  # noqa: E712
        .order_by(SavedItem.created_at.desc())
        .limit(5)
    ).scalars().all()

    recent_cols = db.execute(
        select(Collection)
        .options(selectinload(Collection.collection_items))
        .order_by(Collection.updated_at.desc())
        .limit(4)
    ).scalars().all()

    jobs = db.execute(
        select(ProcessingJob, SavedItem.title, SavedItem.url)
        .join(SavedItem, SavedItem.id == ProcessingJob.item_id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(8)
    ).all()

    recent_activity = [
        {
            "id": job.id,
            "item_id": job.item_id,
            "title": title or url,
            "job_type": job.job_type,
            "status": job.status,
            "created_at": job.created_at.isoformat(),
        }
        for job, title, url in jobs
    ]

    return DashboardOut(
        total_resources=total_resources,
        unfinished_count=unfinished_count,
        collections_count=collections_count,
        ready_count=ready_count,
        recently_saved=[serialize_item_summary(i) for i in recent_items],
        unfinished_items=[serialize_item_summary(i) for i in unfinished_items],
        platform_breakdown=platform_breakdown,
        recent_collections=[serialize_collection(c, include_items=False) for c in recent_cols],
        recent_activity=recent_activity,
    )
