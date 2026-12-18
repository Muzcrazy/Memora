from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
PDF_EXTS = {".pdf"}
DOCX_EXTS = {".docx"}
SPREADSHEET_EXTS = {".csv", ".xlsx"}
TEXT_EXTS = {".txt", ".md", ".markdown", ".rst", ".log"}
DATA_EXTS = {".json", ".yaml", ".yml", ".toml", ".xml"}
CODE_LANG_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "scss",
    ".sql": "sql",
    ".sh": "shell",
    ".zsh": "shell",
    ".swift": "swift",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".c": "c",
    ".cpp": "cpp",
    ".h": "c-header",
}

SUPPORTED_EXTENSIONS = (
    IMAGE_EXTS
    | PDF_EXTS
    | DOCX_EXTS
    | SPREADSHEET_EXTS
    | TEXT_EXTS
    | DATA_EXTS
    | set(CODE_LANG_MAP.keys())
)


@dataclass
class FileExtractionResult:
    title: str
    description: Optional[str] = None
    main_text: Optional[str] = None
    page_count: Optional[int] = None
    ocr_applied: bool = False
    thumbnail_bytes: Optional[bytes] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    extraction_status: str = "completed"
    error_message: Optional[str] = None


def is_supported_extension(ext: str) -> bool:
    return ext.lower() in SUPPORTED_EXTENSIONS


def classify_file_platform_and_category(ext: str) -> tuple[str, str]:
    low = ext.lower()
    if low in PDF_EXTS:
        return "pdf", "document"
    if low in IMAGE_EXTS:
        return "image", "image"
    if low in DOCX_EXTS:
        return "document", "document"
    if low in SPREADSHEET_EXTS:
        return "spreadsheet", "dataset"
    if low in TEXT_EXTS:
        return "document", "notes"
    if low in DATA_EXTS:
        return "code", "data"
    if low in CODE_LANG_MAP:
        return "code", "source-code"
    return "file", "file"


def _extract_pdf(file_path: Path) -> FileExtractionResult:
    import fitz  # PyMuPDF

    doc = fitz.open(str(file_path))
    page_count = len(doc)
    pages_text: List[str] = []
    ocr_applied = False
    thumb_bytes: Optional[bytes] = None

    try:
        for page_idx in range(page_count):
            page = doc[page_idx]
            if page_idx == 0:
                try:
                    pix = page.get_pixmap(matrix=fitz.Matrix(0.6, 0.6))
                    thumb_bytes = pix.tobytes("png")
                except Exception:
                    thumb_bytes = None

            txt = (page.get_text("text") or "").strip()
            if len(txt) < 25:
                # Scanned page fallback via local Tesseract OCR
                try:
                    import pytesseract
                    from PIL import Image

                    pix_ocr = page.get_pixmap(dpi=180)
                    img = Image.open(io.BytesIO(pix_ocr.tobytes("png")))
                    ocr_txt = (pytesseract.image_to_string(img) or "").strip()
                    if ocr_txt:
                        txt = ocr_txt
                        ocr_applied = True
                except Exception:
                    pass

            if txt:
                pages_text.append(f"[Page {page_idx + 1}]\n{txt}")
    finally:
        doc.close()

    combined = "\n\n".join(pages_text)[:24000]
    return FileExtractionResult(
        title=file_path.stem,
        description=f"PDF document ({page_count} page{'s' if page_count != 1 else ''})",
        main_text=combined or None,
        page_count=page_count,
        ocr_applied=ocr_applied,
        thumbnail_bytes=thumb_bytes,
        metadata={"page_count": page_count, "ocr_applied": ocr_applied},
        extraction_status="completed" if combined else "partial",
        error_message=None if combined else "No selectable or OCR text found in PDF.",
    )


def _extract_image(file_path: Path) -> FileExtractionResult:
    from PIL import Image

    ocr_text = ""
    ocr_applied = False
    width = height = 0
    img_format = ""
    thumb_bytes: Optional[bytes] = None

    with Image.open(file_path) as img:
        width, height = img.size
        img_format = img.format or file_path.suffix.lstrip(".").upper()

        # Generate thumbnail (max 480px)
        thumb = img.copy()
        thumb.thumbnail((480, 480))
        if thumb.mode not in ("RGB", "RGBA"):
            thumb = thumb.convert("RGB")
        buf = io.BytesIO()
        thumb.save(buf, format="PNG")
        thumb_bytes = buf.getvalue()

        # Local OCR via Tesseract
        try:
            import pytesseract

            ocr_raw = (pytesseract.image_to_string(img) or "").strip()
            if ocr_raw:
                ocr_text = ocr_raw[:12000]
                ocr_applied = True
        except Exception:
            pass

    return FileExtractionResult(
        title=file_path.name,
        description=f"{img_format} image ({width}x{height})",
        main_text=ocr_text or None,
        ocr_applied=ocr_applied,
        thumbnail_bytes=thumb_bytes,
        metadata={"width": width, "height": height, "format": img_format, "ocr_applied": ocr_applied},
        extraction_status="completed",
    )


def _extract_docx(file_path: Path) -> FileExtractionResult:
    import docx

    document = docx.Document(str(file_path))
    headings: List[str] = []
    paragraphs: List[str] = []
    for p in document.paragraphs:
        txt = (p.text or "").strip()
        if not txt:
            continue
        style_name = (p.style.name or "").lower() if p.style else ""
        if "heading" in style_name or "title" in style_name:
            headings.append(txt)
        paragraphs.append(txt)

    for table in document.tables:
        for row in table.rows[:50]:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                paragraphs.append(" | ".join(cells))

    combined = "\n".join(paragraphs)[:24000]
    return FileExtractionResult(
        title=headings[0] if headings else file_path.stem,
        description=f"Word document ({len(paragraphs)} blocks)",
        main_text=combined or None,
        metadata={"headings": headings[:20]},
        extraction_status="completed" if combined else "partial",
    )


def _extract_spreadsheet(file_path: Path, ext: str) -> FileExtractionResult:
    if ext == ".csv":
        raw = file_path.read_text(encoding="utf-8", errors="replace")
        reader = csv.reader(io.StringIO(raw))
        rows = [r for _, r in zip(range(200), reader)]
        headers = rows[0] if rows else []
        lines = [" | ".join(r) for r in rows]
        return FileExtractionResult(
            title=file_path.name,
            description=f"CSV table ({len(headers)} columns, {len(rows)} sampled rows)",
            main_text="\n".join(lines)[:20000],
            metadata={"headers": headers[:30], "row_sample_count": len(rows)},
            extraction_status="completed",
        )

    import openpyxl

    wb = openpyxl.load_workbook(str(file_path), read_only=True, data_only=True)
    sheet_names = list(wb.sheetnames)
    blocks: List[str] = []
    headers_by_sheet: Dict[str, List[str]] = {}
    try:
        for sname in sheet_names[:10]:
            ws = wb[sname]
            blocks.append(f"[Sheet: {sname}]")
            row_idx = 0
            for row in ws.iter_rows(values_only=True):
                vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if not vals:
                    continue
                if row_idx == 0:
                    headers_by_sheet[sname] = vals[:30]
                blocks.append(" | ".join(vals))
                row_idx += 1
                if row_idx >= 120:
                    break
    finally:
        wb.close()

    return FileExtractionResult(
        title=file_path.name,
        description=f"Excel workbook ({len(sheet_names)} sheet{'s' if len(sheet_names) != 1 else ''})",
        main_text="\n".join(blocks)[:24000],
        metadata={"sheets": sheet_names, "headers": headers_by_sheet},
        extraction_status="completed",
    )


def _extract_text_or_code(file_path: Path, ext: str) -> FileExtractionResult:
    raw = file_path.read_text(encoding="utf-8", errors="replace")
    lines = raw.splitlines()
    lang = CODE_LANG_MAP.get(ext)

    if ext in {".md", ".markdown"}:
        headings = [ln.lstrip("# ").strip() for ln in lines if ln.strip().startswith("#")]
        return FileExtractionResult(
            title=headings[0] if headings else file_path.stem,
            description=f"Markdown document ({len(lines)} lines)",
            main_text=raw[:24000],
            metadata={"headings": headings[:25], "line_count": len(lines)},
            extraction_status="completed",
        )

    if ext == ".json":
        keys: List[str] = []
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                keys = [str(k) for k in list(parsed.keys())[:30]]
        except Exception:
            pass
        return FileExtractionResult(
            title=file_path.name,
            description=f"JSON file ({len(lines)} lines)",
            main_text=raw[:24000],
            metadata={"top_level_keys": keys, "line_count": len(lines)},
            extraction_status="completed",
        )

    if lang:
        symbols = re.findall(
            r"^(?:def|class|function|const|export\s+(?:const|function|class)|func|struct)\s+([A-Za-z0-9_]+)",
            raw,
            flags=re.MULTILINE,
        )
        return FileExtractionResult(
            title=file_path.name,
            description=f"{lang} source file ({len(lines)} lines)",
            main_text=raw[:24000],
            metadata={"language": lang, "line_count": len(lines), "symbols": symbols[:30]},
            extraction_status="completed",
        )

    return FileExtractionResult(
        title=file_path.name,
        description=f"Text file ({len(lines)} lines)",
        main_text=raw[:24000],
        metadata={"line_count": len(lines)},
        extraction_status="completed",
    )


def extract_file_content(file_path: Path, ext: str) -> FileExtractionResult:
    low = ext.lower()
    try:
        if low in PDF_EXTS:
            return _extract_pdf(file_path)
        if low in IMAGE_EXTS:
            return _extract_image(file_path)
        if low in DOCX_EXTS:
            return _extract_docx(file_path)
        if low in SPREADSHEET_EXTS:
            return _extract_spreadsheet(file_path, low)
        return _extract_text_or_code(file_path, low)
    except Exception as exc:
        return FileExtractionResult(
            title=file_path.name,
            extraction_status="failed",
            error_message=f"File extraction error: {exc}",
        )
