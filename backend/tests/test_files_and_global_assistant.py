from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import docx
import fitz
import openpyxl
from PIL import Image, ImageDraw

from app.config import settings
from app.services.vector_store import get_vector_store


def _make_pdf_bytes(text_pages: list[str]) -> bytes:
    doc = fitz.open()
    for txt in text_pages:
        page = doc.new_page()
        page.insert_text((72, 72), txt, fontsize=14)
    return doc.tobytes()


def _make_image_with_text(text: str) -> bytes:
    img = Image.new("RGB", (600, 160), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((24, 60), text, fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_scanned_pdf_bytes(text: str) -> bytes:
    png_bytes = _make_image_with_text(text)
    doc = fitz.open()
    page = doc.new_page(width=600, height=200)
    page.insert_image(fitz.Rect(0, 0, 600, 160), stream=png_bytes)
    return doc.tobytes()


def _make_docx_bytes() -> bytes:
    d = docx.Document()
    d.add_heading("Memora Architecture", level=1)
    d.add_paragraph("Local-first SQLite and Qdrant semantic memory.")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _make_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Metrics"
    ws.append(["Service", "Status"])
    ws.append(["Qdrant", "Online"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_pdf_ocr_docx_xlsx_code_duplicate_and_deletion(client):
    with patch("app.services.file_pipeline.generate_resource_insights", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")), \
         patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=[0.5, 0.5, 0.0, 0.0]):

        # 1. Multi-page PDF extraction
        pdf_bytes = _make_pdf_bytes(["Page one Kubernetes guide", "Page two Helm charts"])
        r_pdf = client.post(
            "/api/files/upload",
            files={"files": ("k8s.pdf", pdf_bytes, "application/pdf")},
            data={"note": "Kubernetes handbook", "tags": "k8s,pdf"},
        )
        assert r_pdf.status_code == 200
        pdf_id = r_pdf.json()["results"][0]["item"]["id"]

        detail = client.get(f"/api/resources/{pdf_id}").json()
        assert detail["resource_type"] == "file"
        assert detail["file_asset"]["page_count"] == 2
        assert "[Page 1]" in detail["extracted_content"]["main_text"]
        assert "[Page 2]" in detail["extracted_content"]["main_text"]

        # Thumbnail & download endpoints work
        assert client.get(f"/api/files/{pdf_id}/thumbnail").status_code == 200
        assert client.get(f"/api/files/{pdf_id}/download").status_code == 200

        # 2. Duplicate SHA-256 detection (allow_duplicate=false returns existing)
        r_dup = client.post(
            "/api/files/upload",
            files={"files": ("k8s-copy.pdf", pdf_bytes, "application/pdf")},
            data={"note": "dup", "allow_duplicate": "false"},
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["results"][0]["duplicate_detected"] is True
        assert r_dup.json()["results"][0]["item"]["id"] == pdf_id

        # 3. Image OCR
        img_bytes = _make_image_with_text("MEMORA OCR TEST")
        r_img = client.post(
            "/api/files/upload",
            files={"files": ("ocr.png", img_bytes, "image/png")},
            data={"note": "OCR screenshot"},
        )
        assert r_img.status_code == 200
        img_id = r_img.json()["results"][0]["item"]["id"]
        img_detail = client.get(f"/api/resources/{img_id}").json()
        assert img_detail["file_asset"]["has_thumbnail"] is True

        # 4. Scanned PDF OCR fallback
        scanned_bytes = _make_scanned_pdf_bytes("SCANNED PDF")
        r_scan = client.post(
            "/api/files/upload",
            files={"files": ("scanned.pdf", scanned_bytes, "application/pdf")},
            data={"note": "Scanned document"},
        )
        assert r_scan.status_code == 200
        scan_id = r_scan.json()["results"][0]["item"]["id"]
        scan_detail = client.get(f"/api/resources/{scan_id}").json()
        assert scan_detail["file_asset"]["page_count"] == 1

        # 5. DOCX & XLSX & Python code
        r_docx = client.post(
            "/api/files/upload",
            files={"files": ("arch.docx", _make_docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            data={"note": "Architecture doc"},
        )
        assert r_docx.status_code == 200
        docx_id = r_docx.json()["results"][0]["item"]["id"]
        assert "Memora Architecture" in client.get(f"/api/resources/{docx_id}").json()["extracted_content"]["main_text"]

        r_xlsx = client.post(
            "/api/files/upload",
            files={"files": ("metrics.xlsx", _make_xlsx_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"note": "Metrics sheet"},
        )
        assert r_xlsx.status_code == 200

        r_py = client.post(
            "/api/files/upload",
            files={"files": ("hello.py", b"def greet():\n    return 'memora'\n", "text/x-python")},
            data={"note": "Python helper"},
        )
        assert r_py.status_code == 200

        # 6. Vault filters by resource_type and file_extension
        files_only = client.get("/api/resources", params={"resource_type": "file"}).json()
        assert all(i["resource_type"] == "file" for i in files_only)
        pdfs_only = client.get("/api/resources", params={"file_extension": ".pdf"}).json()
        assert len(pdfs_only) >= 2

        # 7. Semantic retrieval of file content & Global Assistant context vs global mode
        ctx_chat = client.post(
            "/api/chat/query",
            json={
                "message": "Summarize this PDF",
                "retrieval_mode": "context",
                "context_route": f"/resources/{pdf_id}",
                "context_item_id": pdf_id,
            },
        )
        assert ctx_chat.status_code == 200
        assert ctx_chat.json()["messages"][1]["sources"][0]["id"] == pdf_id

        global_chat = client.post(
            "/api/chat/query",
            json={
                "conversation_id": ctx_chat.json()["id"],
                "message": "What did I save about Kubernetes?",
                "retrieval_mode": "global",
                "context_route": "/vault",
            },
        )
        assert global_chat.status_code == 200
        assert any(s["id"] == pdf_id for s in global_chat.json()["messages"][-1]["sources"])

        # Settings status awareness
        stat_chat = client.post(
            "/api/chat/query",
            json={"message": "Is Ollama running?", "context_route": "/settings"},
        )
        assert stat_chat.status_code == 200
        assert "Ollama" in stat_chat.json()["messages"][-1]["content"]

        # 8. Safe file deletion removes disk directory and DB record
        stored_dir = settings.resolved_files_dir() / pdf_id
        assert stored_dir.exists()
        assert client.delete(f"/api/resources/{pdf_id}").status_code == 204
        assert not stored_dir.exists()


def test_file_rejections_and_local_path_import_independence(client):
    # Unsupported format -> 415
    bad_ext = client.post(
        "/api/files/upload",
        files={"files": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_ext.status_code == 415

    # Large file rejection -> 413
    orig_max = settings.max_upload_bytes
    settings.max_upload_bytes = 64
    try:
        too_big = client.post(
            "/api/files/upload",
            files={"files": ("big.txt", b"x" * 128, "text/plain")},
        )
        assert too_big.status_code == 413
    finally:
        settings.max_upload_bytes = orig_max

    # Missing path -> 404
    missing = client.post("/api/files/inspect-path", json={"path": "/tmp/definitely_missing_memora_file.pdf"})
    assert missing.status_code == 404

    # Local path import survives original source file deletion
    with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as tf:
        tf.write(b"# Local Note\nIndependent copy test.\n")
        temp_path = tf.name

    try:
        insp = client.post("/api/files/inspect-path", json={"path": temp_path})
        assert insp.status_code == 200
        assert insp.json()["extension"] == ".md"

        with patch("app.services.file_pipeline.generate_resource_insights", new_callable=AsyncMock, return_value=(None, None, "Ollama offline")), \
             patch("app.services.vector_store.generate_embedding", new_callable=AsyncMock, return_value=None):
            imp = client.post("/api/files/import-path", json={"path": temp_path, "note": "Imported from Mac path"})
            assert imp.status_code == 201
            imp_id = imp.json()["id"]
    finally:
        os.unlink(temp_path)

    # Original file deleted from /tmp, yet Memora still serves its stored copy
    assert not os.path.exists(temp_path)
    dl = client.get(f"/api/files/{imp_id}/download")
    assert dl.status_code == 200
    assert b"Independent copy test" in dl.content
