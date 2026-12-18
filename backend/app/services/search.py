from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.models import AIInsight, CollectionItem, FileAsset, ItemTag, SavedItem
from app.services.vector_store import get_vector_store


@dataclass
class HybridMatch:
    item: SavedItem
    score: float
    reasons: List[str] = field(default_factory=list)


FIELD_LABELS = {
    "resource": "title/metadata",
    "note": "personal note",
    "ai_summary": "AI summary & intention",
    "chunk": "extracted content",
}


async def hybrid_search_items(
    db: Session,
    *,
    q: Optional[str] = None,
    resource_type: Optional[str] = None,
    file_extension: Optional[str] = None,
    platform: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    unfinished_only: bool = False,
    collection_id: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = 20,
) -> List[HybridMatch]:
    """Combine FTS5 keyword retrieval and Qdrant semantic retrieval via Reciprocal Rank Fusion."""
    keyword_items = search_items(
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
        sort="relevance" if q else "newest",
        limit=max(limit, 25),
    )

    if not q or not q.strip():
        return [
            HybridMatch(item=it, score=1.0 / (idx + 1), reasons=["filter match"])
            for idx, it in enumerate(keyword_items[:limit])
        ]

    semantic_hits = await get_vector_store().semantic_search(
        q.strip(),
        platform=platform,
        category=category,
        unfinished_only=unfinished_only,
        limit=max(limit, 25),
    )

    scores: Dict[str, float] = {}
    reasons_map: Dict[str, List[str]] = {}
    items_by_id: Dict[str, SavedItem] = {}

    for rank, it in enumerate(keyword_items):
        items_by_id[it.id] = it
        scores[it.id] = scores.get(it.id, 0.0) + (1.0 / (60.0 + rank))
        reasons_map.setdefault(it.id, []).append("keyword match")

    missing_ids = [h.item_id for h in semantic_hits if h.item_id not in items_by_id]
    if missing_ids:
        stmt = (
            select(SavedItem)
            .options(
                selectinload(SavedItem.notes),
                selectinload(SavedItem.extracted_content),
                selectinload(SavedItem.ai_insights),
                selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
                selectinload(SavedItem.collection_items).selectinload(CollectionItem.collection),
                selectinload(SavedItem.file_asset),
            )
            .where(SavedItem.id.in_(missing_ids))
        )
        if status and status != "all":
            stmt = stmt.where(SavedItem.processing_status == status)
        if resource_type and resource_type != "all":
            stmt = stmt.where(SavedItem.resource_type == resource_type)
        if file_extension and file_extension != "all":
            ext_norm = file_extension if file_extension.startswith(".") else f".{file_extension}"
            stmt = stmt.join(FileAsset).where(FileAsset.file_extension == ext_norm.lower())
        if collection_id:
            stmt = stmt.join(CollectionItem).where(CollectionItem.collection_id == collection_id)
        if date_from:
            stmt = stmt.where(SavedItem.created_at >= date_from)
        if date_to:
            stmt = stmt.where(SavedItem.created_at <= date_to)
        for it in db.execute(stmt).scalars().all():
            items_by_id[it.id] = it

    for rank, hit in enumerate(semantic_hits):
        if hit.item_id not in items_by_id:
            continue
        scores[hit.item_id] = scores.get(hit.item_id, 0.0) + (1.2 / (60.0 + rank))
        field_desc = ", ".join(FIELD_LABELS.get(f, f) for f in sorted(hit.matched_fields))
        reasons_map.setdefault(hit.item_id, []).append(
            f"semantic similarity ({field_desc}, {hit.score:.2f})"
        )

    ordered_ids = sorted(scores.keys(), key=lambda iid: scores[iid], reverse=True)
    return [
        HybridMatch(
            item=items_by_id[iid],
            score=scores[iid],
            reasons=reasons_map.get(iid, []),
        )
        for iid in ordered_ids[:limit]
        if iid in items_by_id
    ]


def sync_item_fts(db: Session, item_id: str) -> None:
    """Upsert a SavedItem's searchable text into the SQLite FTS5 index."""
    item = db.execute(
        select(SavedItem)
        .options(
            selectinload(SavedItem.notes),
            selectinload(SavedItem.extracted_content),
            selectinload(SavedItem.ai_insights),
            selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
        )
        .where(SavedItem.id == item_id)
    ).scalar_one_or_none()

    db.execute(text("DELETE FROM items_fts WHERE item_id = :item_id"), {"item_id": item_id})
    if not item:
        db.commit()
        return

    user_note = " ".join(n.content for n in item.notes if n.content)
    extracted_parts = []
    if item.extracted_content:
        if item.extracted_content.raw_title:
            extracted_parts.append(item.extracted_content.raw_title)
        if item.extracted_content.description:
            extracted_parts.append(item.extracted_content.description)
        if item.extracted_content.main_text:
            extracted_parts.append(item.extracted_content.main_text[:6000])
    extracted_text = " ".join(extracted_parts)

    ai_summary = item.ai_insights.summary if item.ai_insights and item.ai_insights.summary else ""
    ai_intention = item.ai_insights.inferred_intention if item.ai_insights and item.ai_insights.inferred_intention else ""
    tech_list = []
    if item.ai_insights and item.ai_insights.technologies_json:
        try:
            tech_list = json.loads(item.ai_insights.technologies_json)
        except Exception:
            tech_list = []

    tags_text = " ".join(it.tag.name for it in item.item_tags if it.tag)
    technologies_text = " ".join(str(t) for t in tech_list)

    db.execute(
        text(
            """
            INSERT INTO items_fts (
                item_id, title, url, user_note, extracted_text,
                ai_summary, ai_intention, tags_text, technologies_text
            ) VALUES (
                :item_id, :title, :url, :user_note, :extracted_text,
                :ai_summary, :ai_intention, :tags_text, :technologies_text
            )
            """
        ),
        {
            "item_id": item.id,
            "title": item.title or "",
            "url": item.url or "",
            "user_note": user_note,
            "extracted_text": extracted_text,
            "ai_summary": ai_summary,
            "ai_intention": ai_intention,
            "tags_text": tags_text,
            "technologies_text": technologies_text,
        },
    )
    db.commit()


def _sanitize_fts_query(raw: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9_.\-]+", raw)
    if not tokens:
        return ""
    return " OR ".join(f'"{t}"*' for t in tokens[:12])


def search_items(
    db: Session,
    *,
    q: Optional[str] = None,
    resource_type: Optional[str] = None,
    file_extension: Optional[str] = None,
    platform: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    unfinished_only: bool = False,
    collection_id: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sort: str = "newest",
    limit: int = 100,
    offset: int = 0,
) -> List[SavedItem]:
    matched_ids_ordered: Optional[List[str]] = None

    if q and q.strip():
        fts_query = _sanitize_fts_query(q.strip())
        fts_ids: List[str] = []
        if fts_query:
            try:
                rows = db.execute(
                    text(
                        """
                        SELECT item_id FROM items_fts
                        WHERE items_fts MATCH :query
                        ORDER BY rank
                        LIMIT 200
                        """
                    ),
                    {"query": fts_query},
                ).fetchall()
                fts_ids = [r[0] for r in rows]
            except Exception:
                fts_ids = []

        # Supplement with case-insensitive substring match on title/url/notes/summary
        like_pat = f"%{q.strip()}%"
        like_rows = db.execute(
            select(SavedItem.id)
            .outerjoin(SavedItem.notes)
            .outerjoin(SavedItem.ai_insights)
            .where(
                or_(
                    SavedItem.title.ilike(like_pat),
                    SavedItem.url.ilike(like_pat),
                    SavedItem.category.ilike(like_pat),
                    SavedItem.platform.ilike(like_pat),
                    AIInsight.summary.ilike(like_pat),
                    AIInsight.inferred_intention.ilike(like_pat),
                )
            )
            .distinct()
        ).scalars().all()

        seen = set(fts_ids)
        combined = list(fts_ids)
        for lid in like_rows:
            if lid not in seen:
                seen.add(lid)
                combined.append(lid)

        if not combined:
            return []
        matched_ids_ordered = combined

    stmt = (
        select(SavedItem)
        .options(
            selectinload(SavedItem.notes),
            selectinload(SavedItem.extracted_content),
            selectinload(SavedItem.ai_insights),
            selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
            selectinload(SavedItem.collection_items).selectinload(CollectionItem.collection),
            selectinload(SavedItem.file_asset),
        )
    )

    if matched_ids_ordered is not None:
        stmt = stmt.where(SavedItem.id.in_(matched_ids_ordered))
    if resource_type and resource_type != "all":
        stmt = stmt.where(SavedItem.resource_type == resource_type)
    if file_extension and file_extension != "all":
        ext_norm = file_extension if file_extension.startswith(".") else f".{file_extension}"
        stmt = stmt.join(FileAsset).where(FileAsset.file_extension == ext_norm.lower())
    if platform and platform != "all":
        stmt = stmt.where(SavedItem.platform == platform)
    if category and category != "all":
        stmt = stmt.where(SavedItem.category == category)
    if status and status != "all":
        stmt = stmt.where(SavedItem.processing_status == status)
    if unfinished_only:
        stmt = stmt.where(SavedItem.is_finished == False)  # noqa: E712
    if collection_id:
        stmt = stmt.join(CollectionItem).where(CollectionItem.collection_id == collection_id)
    if date_from:
        stmt = stmt.where(SavedItem.created_at >= date_from)
    if date_to:
        stmt = stmt.where(SavedItem.created_at <= date_to)

    if sort == "oldest":
        stmt = stmt.order_by(SavedItem.created_at.asc())
    elif sort == "title":
        stmt = stmt.order_by(func.lower(SavedItem.title).asc())
    else:
        stmt = stmt.order_by(SavedItem.created_at.desc())

    items = list(db.execute(stmt.offset(offset).limit(limit)).scalars().all())

    if sort == "relevance" and matched_ids_ordered is not None:
        rank_map = {item_id: idx for idx, item_id in enumerate(matched_ids_ordered)}
        items.sort(key=lambda it: rank_map.get(it.id, 999999))

    return items
