from __future__ import annotations

from unittest.mock import AsyncMock, patch

from app.services.platform import detect_platform


def test_all_platforms_detection():
    assert detect_platform("https://github.com/fastapi/fastapi") == "github"
    assert detect_platform("https://www.linkedin.com/posts/example-post") == "linkedin"
    assert detect_platform("https://www.instagram.com/reel/C123456/") == "instagram"
    assert detect_platform("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "youtube"
    assert detect_platform("https://rezifi.com/") == "website"


def test_chrome_extension_authentication_and_rotation(client):
    # Without token, /api/auth/verify fails with 401
    unauth = client.get("/api/auth/verify")
    assert unauth.status_code == 401

    # Foreign website origin without token is blocked (CSRF/DNS-rebinding protection)
    foreign_unauth = client.get(
        "/api/settings",
        headers={"Origin": "https://evil.example.com"},
    )
    assert foreign_unauth.status_code == 401

    # Extension origin without token is blocked
    ext_unauth = client.post(
        "/api/resources/capture",
        headers={"Origin": "chrome-extension://abcdefghijklmnop"},
        json={"url": "https://example.com/ext-test", "note": "test", "tags": []},
    )
    assert ext_unauth.status_code == 401

    # Fetch token from settings
    settings_res = client.get("/api/settings")
    assert settings_res.status_code == 200
    token = settings_res.json()["api_token"]
    assert len(token) >= 16

    # Valid token passes /api/auth/verify
    auth_ok = client.get("/api/auth/verify", headers={"X-Memora-Token": token})
    assert auth_ok.status_code == 200
    assert auth_ok.json()["authenticated"] is True

    # Valid token + extension origin succeeds
    with patch("app.services.pipeline.extract_url_metadata", new_callable=AsyncMock) as mock_ext, \
         patch("app.services.pipeline.generate_resource_insights", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")), \
         patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None):
        from app.services.extractor import ExtractionResult
        mock_ext.return_value = ExtractionResult(raw_title="Ext Page", extraction_status="completed")
        ext_ok = client.post(
            "/api/resources/capture",
            headers={
                "Origin": "chrome-extension://abcdefghijklmnop",
                "X-Memora-Token": token,
            },
            json={"url": "https://www.linkedin.com/posts/memora-v1", "note": "Saved from Chrome extension", "tags": ["linkedin"]},
        )
        assert ext_ok.status_code == 201
        assert ext_ok.json()["item"]["platform"] == "linkedin"

    # Rotate token invalidates old token
    rot = client.post("/api/settings/rotate-token")
    assert rot.status_code == 200
    new_token = rot.json()["api_token"]
    assert new_token != token
    assert client.get("/api/auth/verify", headers={"X-Memora-Token": token}).status_code == 401
    assert client.get("/api/auth/verify", headers={"X-Memora-Token": new_token}).status_code == 200


def test_backup_export_and_restore_roundtrip(client):
    backup = client.get("/api/settings/backup")
    assert backup.status_code == 200
    payload = backup.json()
    assert len(payload["items"]) >= 1

    # Add a synthetic item into backup payload to verify restore inserts missing items safely
    payload["items"].append(
        {
            "id": "synthetic-restore-id",
            "url": "https://www.instagram.com/reel/restore-test/",
            "title": "Restored Instagram Reel",
            "platform": "instagram",
            "category": "social-post",
            "notes": ["Restored from backup"],
            "tags": [{"name": "restored", "source": "user"}],
            "actions": [],
        }
    )
    restore = client.post("/api/settings/restore", json=payload)
    assert restore.status_code == 200
    assert restore.json()["restored_items"] >= 1
