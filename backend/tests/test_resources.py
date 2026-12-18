from __future__ import annotations

from unittest.mock import AsyncMock, patch


def test_quick_capture_and_persistence_when_extraction_fails(client):
    with patch("app.services.pipeline.extract_url_metadata", new_callable=AsyncMock) as mock_ext, \
         patch("app.services.pipeline.generate_resource_insights", new_callable=AsyncMock) as mock_ai:
        from app.services.extractor import ExtractionResult
        mock_ext.return_value = ExtractionResult(
            raw_title="Example Failed Site",
            extraction_status="failed",
            error_message="Simulated network timeout",
        )
        mock_ai.return_value = (None, None, "Ollama offline")

        resp = client.post(
            "/api/resources/capture",
            json={
                "url": "https://example.com/cursor-guide",
                "note": "Save this Cursor IDE workflow for dark mode UI",
                "tags": ["cursor", "dark-mode"],
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        item_id = data["item"]["id"]
        assert data["item"]["user_note"] == "Save this Cursor IDE workflow for dark mode UI"

    # Resource must still exist even after failed extraction
    detail = client.get(f"/api/resources/{item_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["url"] == "https://example.com/cursor-guide"
    assert body["user_note"] == "Save this Cursor IDE workflow for dark mode UI"
    assert body["processing_status"] in {"partial", "failed"}

    # Duplicate check
    dup = client.get("/api/resources/check-duplicate", params={"url": "https://example.com/cursor-guide/"})
    assert dup.status_code == 200
    assert dup.json()["duplicate"] is True

    # Action items CRUD
    act_resp = client.post(f"/api/resources/{item_id}/actions", json={"title": "Test Cursor shortcut"})
    assert act_resp.status_code == 201
    act_id = act_resp.json()["id"]

    patch_act = client.patch(f"/api/resources/{item_id}/actions/{act_id}", json={"is_completed": True})
    assert patch_act.status_code == 200
    assert patch_act.json()["is_completed"] is True
