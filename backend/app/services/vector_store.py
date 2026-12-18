from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import ensure_data_dir, settings
from app.models import ItemTag, SavedItem
from app.services.ollama_client import generate_embedding

logger = logging.getLogger(__name__)


@dataclass
class SemanticHit:
    item_id: str
    score: float
    matched_fields: Set[str] = field(default_factory=set)


def deterministic_point_id(item_id: str, vector_type: str, chunk_index: int = 0) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{item_id}:{vector_type}:{chunk_index}"))


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 150, max_chunks: int = 8) -> List[str]:
    clean = (text or "").strip()
    if not clean:
        return []
    chunks: List[str] = []
    start = 0
    while start < len(clean) and len(chunks) < max_chunks:
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end])
        if end >= len(clean):
            break
        start = max(0, end - overlap)
    return chunks


class QdrantVectorStore:
    """Local-persistent (or remote) Qdrant vector index for Memora. SQLite remains source of truth."""

    def __init__(self) -> None:
        self._client: Optional[QdrantClient] = None
        self._client_key: Optional[str] = None
        self._unavailable_reason: Optional[str] = None

    def _target_key(self) -> str:
        if settings.qdrant_url:
            return f"url:{settings.qdrant_url}"
        return f"path:{settings.resolved_qdrant_path()}"

    def _get_client(self) -> Optional[QdrantClient]:
        key = self._target_key()
        if self._client is not None and self._client_key == key:
            return self._client

        self.close()
        try:
            if settings.qdrant_url:
                self._client = QdrantClient(url=settings.qdrant_url, timeout=5.0)
            else:
                ensure_data_dir()
                qpath: Path = settings.resolved_qdrant_path()
                qpath.mkdir(parents=True, exist_ok=True)
                self._client = QdrantClient(path=str(qpath))
            self._client_key = key
            self._unavailable_reason = None
            return self._client
        except Exception as exc:
            self._unavailable_reason = str(exc)
            logger.warning("Qdrant unavailable: %s", exc)
            self._client = None
            return None

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                pass
        self._client = None
        self._client_key = None

    def _ensure_collection(self, client: QdrantClient, vector_dim: int) -> bool:
        col = settings.qdrant_collection
        try:
            if client.collection_exists(col):
                info = client.get_collection(col)
                existing_size = getattr(info.config.params.vectors, "size", None)
                if existing_size is not None and existing_size != vector_dim:
                    # Embedding model dimension changed — recreate secondary index cleanly
                    client.delete_collection(col)
                else:
                    return True
            client.create_collection(
                collection_name=col,
                vectors_config=VectorParams(size=vector_dim, distance=Distance.COSINE),
            )
            return True
        except Exception as exc:
            self._unavailable_reason = str(exc)
            logger.warning("Failed to ensure Qdrant collection: %s", exc)
            return False

    def delete_item_vectors(self, item_id: str) -> bool:
        client = self._get_client()
        if client is None:
            return False
        col = settings.qdrant_collection
        try:
            if not client.collection_exists(col):
                return True
            client.delete(
                collection_name=col,
                points_selector=FilterSelector(
                    filter=Filter(
                        must=[FieldCondition(key="item_id", match=MatchValue(value=item_id))]
                    )
                ),
            )
            return True
        except Exception as exc:
            logger.warning("Failed to delete Qdrant vectors for %s: %s", item_id, exc)
            return False

    async def index_item(self, db: Session, item_id: str) -> int:
        """Index resource, personal note, AI summary, and content chunks into Qdrant."""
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

        if not item:
            self.delete_item_vectors(item_id)
            return 0

        client = self._get_client()
        if client is None:
            return 0

        tags_str = ", ".join(it.tag.name for it in item.item_tags if it.tag)
        resource_text = (
            f"Title: {item.title or item.url}\n"
            f"URL: {item.url}\n"
            f"Platform: {item.platform} | Category: {item.category}\n"
            f"Tags: {tags_str}"
        ).strip()

        segments: List[tuple[str, int, str]] = [("resource", 0, resource_text)]

        user_note = "\n".join(n.content for n in item.notes if n.content).strip()
        if user_note:
            segments.append(("note", 0, user_note))

        if item.ai_insights:
            ai_parts = []
            if item.ai_insights.summary:
                ai_parts.append(item.ai_insights.summary)
            if item.ai_insights.inferred_intention:
                ai_parts.append(f"Intention: {item.ai_insights.inferred_intention}")
            ai_text = "\n".join(ai_parts).strip()
            if ai_text:
                segments.append(("ai_summary", 0, ai_text))

        if item.extracted_content and item.extracted_content.main_text:
            for idx, chunk in enumerate(chunk_text(item.extracted_content.main_text)):
                segments.append(("chunk", idx, chunk))

        points: List[PointStruct] = []
        vector_dim: Optional[int] = None

        for vtype, chunk_idx, text_val in segments:
            vec = await generate_embedding(text_val)
            if vec is None:
                continue
            if vector_dim is None:
                vector_dim = len(vec)
            elif len(vec) != vector_dim:
                continue

            points.append(
                PointStruct(
                    id=deterministic_point_id(item.id, vtype, chunk_idx),
                    vector=vec,
                    payload={
                        "item_id": item.id,
                        "vector_type": vtype,
                        "chunk_index": chunk_idx,
                        "platform": item.platform,
                        "category": item.category,
                        "is_finished": bool(item.is_finished),
                        "text_preview": text_val[:240],
                    },
                )
            )

        if not points or vector_dim is None:
            return 0

        if not self._ensure_collection(client, vector_dim):
            return 0

        # Remove stale vectors for this item before upserting current set
        self.delete_item_vectors(item.id)
        try:
            client.upsert(collection_name=settings.qdrant_collection, points=points)
            return len(points)
        except Exception as exc:
            self._unavailable_reason = str(exc)
            logger.warning("Failed to upsert Qdrant points for %s: %s", item.id, exc)
            return 0

    async def semantic_search(
        self,
        query: str,
        *,
        platform: Optional[str] = None,
        category: Optional[str] = None,
        unfinished_only: bool = False,
        limit: int = 20,
    ) -> List[SemanticHit]:
        client = self._get_client()
        if client is None:
            return []

        col = settings.qdrant_collection
        try:
            if not client.collection_exists(col):
                return []
        except Exception:
            return []

        query_vec = await generate_embedding(query)
        if query_vec is None:
            return []

        conditions: List[FieldCondition] = []
        if platform and platform != "all":
            conditions.append(FieldCondition(key="platform", match=MatchValue(value=platform)))
        if category and category != "all":
            conditions.append(FieldCondition(key="category", match=MatchValue(value=category)))
        if unfinished_only:
            conditions.append(FieldCondition(key="is_finished", match=MatchValue(value=False)))

        qfilter = Filter(must=conditions) if conditions else None

        try:
            resp = client.query_points(
                collection_name=col,
                query=query_vec,
                query_filter=qfilter,
                score_threshold=0.35,
                limit=max(limit * 3, 30),
                with_payload=True,
            )
            hits_raw = resp.points
        except Exception as exc:
            self._unavailable_reason = str(exc)
            logger.warning("Qdrant semantic_search failed: %s", exc)
            return []

        by_item: Dict[str, SemanticHit] = {}
        for pt in hits_raw:
            payload = pt.payload or {}
            item_id = payload.get("item_id")
            if not item_id:
                continue
            vtype = str(payload.get("vector_type") or "resource")
            score = float(pt.score)
            if item_id not in by_item:
                by_item[item_id] = SemanticHit(
                    item_id=str(item_id),
                    score=score,
                    matched_fields={vtype},
                )
            else:
                if score > by_item[item_id].score:
                    by_item[item_id].score = score
                by_item[item_id].matched_fields.add(vtype)

        ranked = sorted(by_item.values(), key=lambda h: h.score, reverse=True)
        return ranked[:limit]

    async def rebuild_index(self, db: Session) -> dict:
        client = self._get_client()
        if client is None:
            return {
                "success": False,
                "indexed_items": 0,
                "total_vectors": 0,
                "error": self._unavailable_reason or "Qdrant unavailable",
            }

        col = settings.qdrant_collection
        try:
            if client.collection_exists(col):
                client.delete_collection(col)
        except Exception as exc:
            return {"success": False, "indexed_items": 0, "total_vectors": 0, "error": str(exc)}

        item_ids = list(db.execute(select(SavedItem.id)).scalars().all())
        indexed_items = 0
        total_vectors = 0
        for item_id in item_ids:
            count = await self.index_item(db, item_id)
            if count > 0:
                indexed_items += 1
                total_vectors += count

        return {
            "success": True,
            "indexed_items": indexed_items,
            "total_vectors": total_vectors,
            "error": None,
        }

    def get_status(self) -> dict:
        client = self._get_client()
        if client is None:
            return {
                "qdrant_online": False,
                "qdrant_path": settings.qdrant_url or str(settings.resolved_qdrant_path()),
                "vector_count": 0,
                "error": self._unavailable_reason,
            }
        col = settings.qdrant_collection
        try:
            if not client.collection_exists(col):
                return {
                    "qdrant_online": True,
                    "qdrant_path": settings.qdrant_url or str(settings.resolved_qdrant_path()),
                    "vector_count": 0,
                    "error": None,
                }
            info = client.get_collection(col)
            count = int(info.points_count or 0)
            return {
                "qdrant_online": True,
                "qdrant_path": settings.qdrant_url or str(settings.resolved_qdrant_path()),
                "vector_count": count,
                "error": None,
            }
        except Exception as exc:
            return {
                "qdrant_online": False,
                "qdrant_path": settings.qdrant_url or str(settings.resolved_qdrant_path()),
                "vector_count": 0,
                "error": str(exc),
            }


_store = QdrantVectorStore()


def get_vector_store() -> QdrantVectorStore:
    return _store
