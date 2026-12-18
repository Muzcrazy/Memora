from __future__ import annotations

from unittest.mock import AsyncMock, patch

from app.database import SessionLocal
from app.models import SavedItem
from app.services.intent_router import classify_intent, extract_urls_with_descriptions


SIX_URL_PROMPT = """Save all these websites separately:

https://www.gnani.ai/text-to-speech-api — Explore this voice AI startup.

https://www.sarvam.ai/ — Indian-language voice technology.

https://hassankazi.vercel.app/#talk — Mouse cursor and real-time voice cloning portfolio.

https://rezifi.com/ — ATS resume score checker.

https://portfolio.faais-k.workers.dev/ — Dark mode to light mode transition.

https://houbb.github.io/monolith-landpage/ — Gold and black UI design inspiration."""


def test_intent_router_and_url_extraction():
    assert classify_intent(SIX_URL_PROMPT) == "CAPTURE"
    assert classify_intent("Add this website to my vault: https://example.com/single — nice tool") == "CAPTURE_SINGLE"
    assert classify_intent("Did I save https://www.sarvam.ai/ already?") == "RECALL"
    assert classify_intent("Explain what https://www.sarvam.ai/ does") == "GENERAL"

    entries = extract_urls_with_descriptions(SIX_URL_PROMPT)
    assert len(entries) == 6
    assert entries[0].url == "https://www.gnani.ai/text-to-speech-api"
    assert "voice AI startup" in entries[0].note
    assert entries[2].url == "https://hassankazi.vercel.app/#talk"
    assert "voice cloning" in entries[2].note
    assert entries[5].url == "https://houbb.github.io/monolith-landpage/"
    assert "Gold and black" in entries[5].note

    # Numbered list + description before URL
    mixed = "1. Great docs: https://react.dev/learn?q=1#hooks\n2. https://github.com/fastapi/fastapi — FastAPI repo"
    m_entries = extract_urls_with_descriptions(mixed)
    assert len(m_entries) == 2
    assert "Great docs" in m_entries[0].note
    assert "FastAPI repo" in m_entries[1].note


def test_recall_and_general_never_create_resources(client):
    before = client.get("/api/resources").json()
    before_ids = {r["id"] for r in before}

    with patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None), \
         patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")):
        r1 = client.post("/api/chat/query", json={"message": "Did I save https://never-saved-recall.example.com/?"})
        assert r1.status_code == 200
        assert r1.json()["messages"][1].get("payload") is None

        r2 = client.post("/api/chat/query", json={"message": "Explain what https://never-saved-general.example.com/ does"})
        assert r2.status_code == 200
        assert r2.json()["messages"][1].get("payload") is None

    after = client.get("/api/resources").json()
    assert {r["id"] for r in after} == before_ids


def test_six_url_conversational_capture_and_bulk_commit_and_retrieval(client):
    with patch("app.services.pipeline.extract_url_metadata", new_callable=AsyncMock) as mock_ext, \
         patch("app.services.pipeline.generate_resource_insights", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")), \
         patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None), \
         patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")):
        from app.services.extractor import ExtractionResult
        mock_ext.return_value = ExtractionResult(raw_title="Captured Site", extraction_status="completed")

        # Step 1: Chat returns bulk capture preview without saving yet
        preview_resp = client.post("/api/chat/query", json={"message": SIX_URL_PROMPT})
        assert preview_resp.status_code == 200
        assistant_msg = preview_resp.json()["messages"][1]
        payload = assistant_msg["payload"]
        assert payload["type"] == "capture_preview"
        assert len(payload["items"]) == 6

        # Step 2: Confirm via POST /api/v1/items/bulk
        bulk_resp = client.post(
            "/api/v1/items/bulk",
            json={
                "items": [
                    {
                        "url": it["url"],
                        "note": it["note"],
                        "tags": ["batch-test"],
                        "collection_ids": [],
                    }
                    for it in payload["items"]
                ]
            },
        )
        assert bulk_resp.status_code == 201
        bdata = bulk_resp.json()
        assert bdata["total"] == 6
        assert bdata["saved"] == 6
        assert bdata["duplicates"] == 0
        assert bdata["failed"] == 0

        # Step 3: Verify Vault + DB persistence + original notes preserved
        vault = client.get("/api/resources", params={"limit": 100}).json()
        vault_urls = {r["url"]: r for r in vault}
        assert "https://www.gnani.ai/text-to-speech-api" in vault_urls
        assert vault_urls["https://www.gnani.ai/text-to-speech-api"]["user_note"] == "Explore this voice AI startup."
        assert vault_urls["https://rezifi.com/"]["user_note"] == "ATS resume score checker."

        # Verify directly in fresh SQLAlchemy session (survives restart)
        with SessionLocal() as db:
            count = db.query(SavedItem).filter(SavedItem.url == "https://www.sarvam.ai/").count()
            assert count == 1

        # Step 4: Duplicate batch + partial failure (SSRF localhost)
        mixed_bulk = client.post(
            "/api/v1/items/bulk",
            json={
                "items": [
                    {"url": "https://www.sarvam.ai/", "note": "dup", "tags": [], "collection_ids": []},
                    {"url": "http://127.0.0.1:8080/secret", "note": "bad", "tags": [], "collection_ids": []},
                    {"url": "https://youtube.com/watch?v=dQw4w9WgXcQ", "note": "Mixed platform video", "tags": [], "collection_ids": []},
                ]
            },
        )
        assert mixed_bulk.status_code == 201
        mdata = mixed_bulk.json()
        assert mdata["duplicates"] == 1
        assert mdata["failed"] == 1
        assert mdata["saved"] == 1

        # Step 5: Memory AI can retrieve captured resources
        recall = client.post("/api/chat/query", json={"message": "What did I save about ATS resume score checker?"})
        assert recall.status_code == 200
        sources = recall.json()["messages"][1]["sources"]
        assert any(s["url"] == "https://rezifi.com/" for s in sources)


def test_qdrant_unavailable_and_management_actions(client):
    with patch("app.services.vector_store.QdrantVectorStore._get_client", return_value=None), \
         patch("app.services.pipeline.extract_url_metadata", new_callable=AsyncMock) as mock_ext, \
         patch("app.services.pipeline.generate_resource_insights", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")), \
         patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")):
        from app.services.extractor import ExtractionResult
        mock_ext.return_value = ExtractionResult(raw_title="Single Chat Item", extraction_status="completed")

        # Single URL capture through chat
        prev = client.post("/api/chat/query", json={"message": "Save this link: https://example.com/qdrant-down — Still works"})
        assert prev.status_code == 200
        assert prev.json()["messages"][1]["payload"]["type"] == "capture_preview"

        bulk = client.post(
            "/api/v1/items/bulk",
            json={"items": [{"url": "https://example.com/qdrant-down", "note": "Still works", "tags": [], "collection_ids": []}]},
        )
        assert bulk.status_code == 201
        assert bulk.json()["saved"] == 1

        # Create collection via Memory AI
        col_chat = client.post("/api/chat/query", json={"message": "Create a collection called Voice AI"})
        assert col_chat.status_code == 200
        assert col_chat.json()["messages"][1]["payload"]["type"] == "collection_created"


EXACT_FAILED_REAL_WORLD_MESSAGE = """I want to save these six websites separately in my vault.

1. https://www.gnani.ai/text-to-speech-api
   Explore this startup and its language model voice technology.

2. https://www.sarvam.ai/
   Explore Indian-language AI voice and speech technology.

3. https://hassankazi.vercel.app/#talk
   I like the mouse cursor interaction and real-time voice cloning on this portfolio.

4. https://rezifi.com/
   Save this for checking ATS scores of resumes.

5. https://portfolio.faais-k.workers.dev/
   I like the dark mode to light mode transition. Save this as a UI inspiration reference.

6. https://houbb.github.io/monolith-landpage/
   I like the gold and black theme, landing page layout and overall visual design. Use this as inspiration for Memora.

Create six separate resources. Preserve all my descriptions as original personal notes. Suggest appropriate categories and tags.

Show me the preview before saving. Do not create duplicate records."""


def test_exact_real_world_failed_message_produces_capture_preview(client):
    assert classify_intent(EXACT_FAILED_REAL_WORLD_MESSAGE) == "CAPTURE"
    entries = extract_urls_with_descriptions(EXACT_FAILED_REAL_WORLD_MESSAGE)
    assert len(entries) == 6
    assert entries[0].note == "Explore this startup and its language model voice technology."
    assert entries[1].note == "Explore Indian-language AI voice and speech technology."
    assert entries[2].note == "I like the mouse cursor interaction and real-time voice cloning on this portfolio."
    assert entries[3].note == "Save this for checking ATS scores of resumes."
    assert entries[4].note == "I like the dark mode to light mode transition. Save this as a UI inspiration reference."
    assert entries[5].note == "I like the gold and black theme, landing page layout and overall visual design. Use this as inspiration for Memora."

    # Also verify additional capture/recall phrases from spec
    for cap_msg in [
        "Save these websites: https://example.com/a https://example.com/b",
        "I want to save these links: https://example.com/a https://example.com/b",
        "Add these URLs to my vault: https://example.com/a https://example.com/b",
        "Store these resources separately: https://example.com/a https://example.com/b",
        "Add this to my collection: https://example.com/a",
        "Save this GitHub repository: https://github.com/fastapi/fastapi",
    ]:
        assert classify_intent(cap_msg) in {"CAPTURE", "CAPTURE_SINGLE"}

    for rec_msg in [
        "Did I save anything about Docker?",
        "What websites have I saved?",
        "Find my previously saved AI tools.",
        "Show me resources related to Cursor.",
    ]:
        assert classify_intent(rec_msg) == "RECALL"

    with patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None), \
         patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")):
        resp = client.post("/api/chat/query", json={"message": EXACT_FAILED_REAL_WORLD_MESSAGE})
        assert resp.status_code == 200
        assistant_msg = resp.json()["messages"][1]
        assert assistant_msg["payload"]["type"] == "capture_preview"
        assert len(assistant_msg["payload"]["items"]) == 6
        assert assistant_msg["payload"]["items"][0]["note"] == "Explore this startup and its language model voice technology."
        assert assistant_msg["payload"]["items"][5]["note"] == "I like the gold and black theme, landing page layout and overall visual design. Use this as inspiration for Memora."
