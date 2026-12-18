from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.config import settings
from app.services.extractor import _extract_github, extract_readme_image_candidates


def _fake_png_bytes() -> bytes:
    # > 1200 bytes so tracking-pixel filter accepts it as a real screenshot
    return b"\x89PNG\r\n\x1a\n" + (b"0" * 1600)


@pytest.mark.asyncio
async def test_github_readme_screenshots_and_relative_paths():
    readme = """
    # Awesome App
    ![Build](https://img.shields.io/badge/build-passing-green)
    ![Contributors](https://contrib.rocks/image?repo=org/app)
    ![Owner](https://avatars.githubusercontent.com/u/12345?v=4)
    ![App Screenshot](./docs/images/screenshot.png)
    """
    candidates = extract_readme_image_candidates(readme, "org", "app", "develop")
    assert len(candidates) == 1
    assert candidates[0] == "https://raw.githubusercontent.com/org/app/develop/docs/images/screenshot.png"

    repo_json = json.dumps({
        "full_name": "org/app",
        "description": "Awesome app",
        "default_branch": "develop",
        "html_url": "https://github.com/org/app",
        "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/12345?v=4"},
    }).encode()

    async def fake_fetch(url, **kwargs):
        if "api.github.com/repos/org/app/readme" in url:
            return url, 200, {}, readme.encode()
        if "api.github.com/repos/org/app" in url:
            return url, 200, {}, repo_json
        if "raw.githubusercontent.com/org/app/develop/docs/images/screenshot.png" in url:
            return url, 200, {"content-type": "image/png"}, _fake_png_bytes()
        return url, 404, {}, b""

    with patch("app.services.extractor.safe_fetch_bytes", side_effect=fake_fetch):
        res = await _extract_github("https://github.com/org/app")
        assert res.thumbnail_url == "https://raw.githubusercontent.com/org/app/develop/docs/images/screenshot.png"
        assert res.thumbnail_bytes is not None
        assert "avatars.githubusercontent.com" not in (res.thumbnail_url or "")


@pytest.mark.asyncio
async def test_github_inaccessible_readme_image_falls_back_to_social_preview():
    readme = "![Broken](./broken.png)"
    repo_json = json.dumps({
        "full_name": "org/social",
        "description": "Social preview repo",
        "default_branch": "main",
        "html_url": "https://github.com/org/social",
        "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/999?v=4"},
    }).encode()
    repo_html = '<html><head><meta property="og:image" content="https://opengraph.githubassets.com/123/org/social" /></head></html>'

    async def fake_fetch(url, **kwargs):
        if "api.github.com/repos/org/social/readme" in url:
            return url, 200, {}, readme.encode()
        if "api.github.com/repos/org/social" in url:
            return url, 200, {}, repo_json
        if "raw.githubusercontent.com" in url:
            return url, 404, {}, b"Not Found"
        if url == "https://github.com/org/social":
            return url, 200, {"content-type": "text/html"}, repo_html.encode()
        if "opengraph.githubassets.com" in url:
            return url, 200, {"content-type": "image/png"}, _fake_png_bytes()
        return url, 404, {}, b""

    with patch("app.services.extractor.safe_fetch_bytes", side_effect=fake_fetch):
        res = await _extract_github("https://github.com/org/social")
        assert res.thumbnail_url == "https://opengraph.githubassets.com/123/org/social"
        assert res.thumbnail_bytes is not None


@pytest.mark.asyncio
async def test_github_only_badges_and_avatars_or_no_images_uses_fallback():
    readme = """
    ![Shield](https://img.shields.io/pypi/v/pkg)
    ![Avatar](https://avatars.githubusercontent.com/u/1?v=4)
    <img src="https://codecov.io/gh/org/noimg/branch/main/graph/badge.svg" />
    """
    assert extract_readme_image_candidates(readme, "org", "noimg", "main") == []

    repo_json = json.dumps({
        "full_name": "org/noimg",
        "description": "No images",
        "default_branch": "main",
        "html_url": "https://github.com/org/noimg",
        "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/1?v=4"},
    }).encode()
    repo_html = '<html><head><meta property="og:image" content="https://avatars.githubusercontent.com/u/1?v=4" /></head></html>'

    async def fake_fetch(url, **kwargs):
        if "api.github.com/repos/org/noimg/readme" in url:
            return url, 200, {}, readme.encode()
        if "api.github.com/repos/org/noimg" in url:
            return url, 200, {}, repo_json
        if url == "https://github.com/org/noimg":
            return url, 200, {"content-type": "text/html"}, repo_html.encode()
        return url, 404, {}, b""

    with patch("app.services.extractor.safe_fetch_bytes", side_effect=fake_fetch):
        res = await _extract_github("https://github.com/org/noimg")
        assert res.thumbnail_url is None
        assert res.thumbnail_bytes is None


def test_shared_directory_inspect_and_import(client):
    with tempfile.TemporaryDirectory() as tmpdir:
        shared_dir = Path(tmpdir)
        (shared_dir / "notes.md").write_text("# Shared Note\nFrom muzamil account.\n", encoding="utf-8")
        (shared_dir / "ignore.exe").write_bytes(b"MZ")

        orig_dir = settings.shared_import_dir
        settings.shared_import_dir = shared_dir
        try:
            listing = client.get("/api/files/shared-directory")
            assert listing.status_code == 200
            ldata = listing.json()
            assert ldata["exists"] is True
            assert ldata["readable"] is True
            names = [f["filename"] for f in ldata["files"]]
            assert names == ["notes.md"]

            with patch("app.services.file_pipeline.generate_resource_insights", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")), \
                 patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None):
                imp = client.post(
                    "/api/files/import-shared",
                    json={"filenames": ["notes.md"], "note": "Imported from shared folder", "tags": ["shared"]},
                )
                assert imp.status_code == 200
                assert imp.json()["imported"] == 1
                item_id = imp.json()["results"][0]["item"]["id"]
                assert client.get(f"/api/files/{item_id}/download").status_code == 200
        finally:
            settings.shared_import_dir = orig_dir


def test_stale_github_avatar_url_is_never_exposed_by_serializer():
    from datetime import datetime, timezone
    from app.models import SavedItem
    from app.services.serializers import serialize_item_summary

    now = datetime.now(timezone.utc)
    item = SavedItem(
        id="test-gh-id",
        user_id="local",
        url="https://github.com/org/repo",
        normalized_url="https://github.com/org/repo",
        title="org/repo",
        platform="github",
        category="code-repository",
        thumbnail_url="https://avatars.githubusercontent.com/u/76811245?v=4",
        processing_status="ready",
        is_finished=False,
        is_archived=False,
        created_at=now,
        updated_at=now,
    )
    out = serialize_item_summary(item)
    assert out.thumbnail_url is None
