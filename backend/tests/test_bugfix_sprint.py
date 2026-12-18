from __future__ import annotations

import os
import tempfile
from unittest.mock import AsyncMock, patch

import fitz


def test_local_path_error_codes_never_return_500(client):
    # Directory rejection -> 400
    with tempfile.TemporaryDirectory() as tmpdir:
        d_resp = client.post("/api/files/inspect-path", json={"path": tmpdir})
        assert d_resp.status_code == 400

    # Missing file -> 404
    m_resp = client.post("/api/files/inspect-path", json={"path": "/tmp/memora_does_not_exist_12345.pdf"})
    assert m_resp.status_code == 404

    # Unsupported extension -> 415
    with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as tf:
        tf.write(b"binary")
        bin_path = tf.name
    try:
        u_resp = client.post("/api/files/inspect-path", json={"path": bin_path})
        assert u_resp.status_code == 415
    finally:
        os.unlink(bin_path)

    # PermissionError during stat/read -> 403 (not 500)
    with patch("pathlib.Path.exists", side_effect=PermissionError("Mocked macOS TCC denial")):
        p_resp = client.post("/api/files/inspect-path", json={"path": "/Users/otheruser/Downloads/secret.pdf"})
        assert p_resp.status_code == 403
        assert "Permission denied" in p_resp.json()["detail"]

    # Valid PDF path inspect -> import -> Vault & PDF extraction
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Bugfix Sprint PDF Import Verification", fontsize=14)
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as pf:
        pf.write(doc.tobytes())
        pdf_path = pf.name
    doc.close()

    try:
        insp = client.post("/api/files/inspect-path", json={"path": pdf_path})
        assert insp.status_code == 200
        assert insp.json()["extension"] == ".pdf"

        with patch("app.services.file_pipeline.generate_resource_insights", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")), \
             patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None):
            imp = client.post("/api/files/import-path", json={"path": pdf_path, "note": "Imported via Mac path"})
            assert imp.status_code == 201
            item_id = imp.json()["id"]
            assert imp.json()["user_note"] == "Imported via Mac path"
            detail = client.get(f"/api/resources/{item_id}").json()
            assert "Bugfix Sprint PDF Import Verification" in detail["extracted_content"]["main_text"]
            assert client.get(f"/api/files/{item_id}/download").status_code == 200
    finally:
        os.unlink(pdf_path)


def test_conversation_creation_switching_and_persistence(client):
    with patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None), \
         patch("app.services.memory_ai.generate_chat_answer", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")):
        # Conv 1
        c1 = client.post("/api/chat/query", json={"message": "First conversation question"})
        assert c1.status_code == 200
        id1 = c1.json()["id"]

        # New Chat (conversation_id=None) creates a separate conversation without overwriting Conv 1
        c2 = client.post("/api/chat/query", json={"conversation_id": None, "message": "Second conversation question"})
        assert c2.status_code == 200
        id2 = c2.json()["id"]
        assert id2 != id1

        convs = client.get("/api/chat/conversations").json()
        ids = {c["id"] for c in convs}
        assert id1 in ids and id2 in ids

        # Delete Conv 2 leaves Conv 1 intact
        assert client.delete(f"/api/chat/conversations/{id2}").status_code == 204
        convs_after = client.get("/api/chat/conversations").json()
        ids_after = {c["id"] for c in convs_after}
        assert id1 in ids_after and id2 not in ids_after
