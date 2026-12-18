from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from app.database import SessionLocal
from app.services.vector_store import get_vector_store


def _semantic_mock_embed(text: str) -> list[float]:
    """Deterministic 4D semantic embedding mapping related concepts to close vectors."""
    low = text.lower()
    # Concept cluster A: containers / virtualization (no shared words between 'containerization' and 'docker')
    if any(w in low for w in ["containerization", "orchestration", "docker", "kubernetes"]):
        return [0.95, 0.05, 0.0, 0.0]
    # Concept cluster B: UI / visual styling
    if any(w in low for w in ["alabaster", "obsidian", "theme", "dark mode", "styling"]):
        return [0.05, 0.95, 0.0, 0.0]
    if "zzzznonexistent" in low:
        return [0.0, 0.0, 0.0, 1.0]
    return [0.0, 0.0, 0.9, 0.1]


@pytest.mark.asyncio
async def test_qdrant_semantic_dedup_delete_rebuild_and_persistence(client):
    store = get_vector_store()

    with patch("app.services.pipeline.extract_url_metadata", new_callable=AsyncMock) as mock_ext, \
         patch("app.services.pipeline.generate_resource_insights", new_callable=AsyncMock) as mock_ai, \
         patch("app.services.vector_store.generate_embedding", side_effect=_semantic_mock_embed):
        from app.services.extractor import ExtractionResult
        mock_ext.return_value = ExtractionResult(
            raw_title="Cloud Native Guide",
            description="Containerization and orchestration patterns",
            main_text="Deep dive into containerization and service orchestration at scale.",
            extraction_status="completed",
        )
        mock_ai.return_value = (None, None, "Ollama offline")

        cap = client.post(
            "/api/resources/capture",
            json={
                "url": "https://example.com/cloud-native",
                "note": "Study containerization workflows",
                "tags": ["cloud"],
            },
        )
        assert cap.status_code == 201
        item_id = cap.json()["item"]["id"]

        # Verify vectors were indexed
        status_before = store.get_status()
        assert status_before["qdrant_online"] is True
        count_first = status_before["vector_count"]
        assert count_first >= 2  # resource + note + chunk

        # 1. Duplicate indexing must not create duplicate vectors
        with SessionLocal() as db:
            await store.index_item(db, item_id)
        assert store.get_status()["vector_count"] == count_first

        # 2. Semantic query with ZERO overlapping words ("docker kubernetes")
        hits = await store.semantic_search("docker kubernetes", limit=5)
        assert any(h.item_id == item_id for h in hits)

        # Memory AI query with no overlapping words
        with patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock) as mock_chat:
            mock_chat.return_value = (None, None, "Ollama offline")
            chat = client.post("/api/chat/query", json={"message": "docker kubernetes"})
            assert chat.status_code == 200
            sources = chat.json()["messages"][1]["sources"]
            assert any(s["id"] == item_id for s in sources)
            matched = next(s for s in sources if s["id"] == item_id)
            assert "semantic similarity" in (matched.get("match_reason") or "")

        # 3. Qdrant restart persistence: close client, reopen from disk, verify vectors & search survive
        store.close()
        assert store.get_status()["vector_count"] == count_first
        hits_after_restart = await store.semantic_search("docker kubernetes", limit=5)
        assert any(h.item_id == item_id for h in hits_after_restart)

        # 4. Complete index rebuild via API
        reindex = client.post("/api/settings/reindex")
        assert reindex.status_code == 200
        assert reindex.json()["success"] is True
        assert reindex.json()["total_vectors"] >= count_first

        # 5. Empty search results (no hallucination)
        with patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock) as mock_chat:
            mock_chat.return_value = (None, None, "Ollama offline")
            empty_chat = client.post("/api/chat/query", json={"message": "zzzznonexistenttopic123"})
            assert empty_chat.status_code == 200
            assert empty_chat.json()["messages"][1]["sources"] == []

        # 6. Resource deletion also deletes its vectors from Qdrant
        del_resp = client.delete(f"/api/resources/{item_id}")
        assert del_resp.status_code == 204
        hits_after_delete = await store.semantic_search("docker kubernetes", limit=5)
        assert not any(h.item_id == item_id for h in hits_after_delete)


def test_ollama_unavailable_graceful_fallback(client):
    with patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None), \
         patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")):
        resp = client.get("/api/resources", params={"q": "nonexistent_xyz_999", "sort": "relevance"})
        assert resp.status_code == 200
        assert resp.json() == []
