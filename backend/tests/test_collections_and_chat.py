from __future__ import annotations

from unittest.mock import AsyncMock, patch


def test_collections_search_memory_ai_and_backup(client):
    with patch("app.services.pipeline.extract_url_metadata", new_callable=AsyncMock) as mock_ext, \
         patch("app.services.pipeline.generate_resource_insights", new_callable=AsyncMock) as mock_ai:
        from app.services.extractor import ExtractionResult
        mock_ext.return_value = ExtractionResult(
            raw_title="tiangolo/fastapi",
            description="FastAPI framework",
            extraction_status="completed",
        )
        mock_ai.return_value = (None, None, "Ollama offline")

        cap = client.post(
            "/api/resources/capture",
            json={
                "url": "https://github.com/tiangolo/fastapi",
                "note": "Clone for Mitra backend API",
                "tags": ["mitra", "python"],
            },
        )
        assert cap.status_code == 201
        item_id = cap.json()["item"]["id"]

    # Create collection & attach item
    col = client.post("/api/collections", json={"name": "Mitra Project", "color": "#D8A84F"})
    assert col.status_code == 201
    col_id = col.json()["id"]

    added = client.post(f"/api/collections/{col_id}/items", json={"item_id": item_id})
    assert added.status_code == 200
    assert added.json()["item_count"] == 1

    # FTS5 keyword search
    search = client.get("/api/resources", params={"q": "Mitra"})
    assert search.status_code == 200
    assert any(r["id"] == item_id for r in search.json())

    # Memory AI grounded query (with Ollama offline fallback)
    with patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = (None, None, "Ollama offline")
        chat = client.post("/api/chat/query", json={"message": "Did I save anything related to my Mitra project?"})
        assert chat.status_code == 200
        msgs = chat.json()["messages"]
        assert len(msgs) == 2
        assert any(s["id"] == item_id for s in msgs[1]["sources"])

    # Dashboard stats
    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    assert dash.json()["total_resources"] >= 1

    # Backup export
    backup = client.get("/api/settings/backup")
    assert backup.status_code == 200
    assert "items" in backup.json()
