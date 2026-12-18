# Memora User Guide

## Capturing Websites
- **Quick Capture:** Click **Add Resource** in the header (or use the inline capture bar on the Dashboard). Paste any URL, add your personal note, tags, and optional collection.
- **Conversational Bulk Capture:** In **Memory AI**, paste one or multiple URLs with descriptions (e.g., *"Save all these websites separately..."*). Memora detects your save intent, extracts each URL and its description, and displays an interactive **Bulk Capture Preview** where you can edit notes/tags/categories, check duplicates, and click **SAVE SELECTED**.
- **Chrome Extension:** Click the Memora icon in Chrome or right-click any page/link/selected quote and choose **Save to Memora**.

## Capturing Files & Media
Click **Add Files** in the header:
1. **Upload / Drag & Drop:** Drop PDFs, images, DOCX, CSV/XLSX, Markdown, TXT, or source code files (up to 50 MB each).
2. **Mac File Path (`~/`):** Paste a readable local path, click **Inspect** to verify metadata and duplicates, then **Confirm Import**.
3. **Shared Folder:** Import files placed in `/Users/Shared/MemoraImports/`.
4. **Native Picker (`Memora.app`):** Press `Cmd+O` (**File -> Import Files...**) to use macOS's native file picker.

## Vault, Collections & Resource Details
- **My Vault (`/vault`):** Search via FTS5 + Qdrant, filter by type (`Websites` / `Files`), extension (`.pdf`, `.png`, `.py`, etc.), platform, category, status, date, or unfinished items, and switch between grid and list views.
- **Resource Details (`/resources/:id`):** View your personal note (kept strictly separate from AI insights), AI summary/intention/technologies, action checklist, related resources, and inline PDF/image previews.
- **Collections (`/collections`):** Create color-coded collections and organize resources.

## Global AI Assistant (`Cmd+J`)
Press `Cmd+J` (macOS) or `Ctrl+J` from any page—or click the floating **Memora AI** button—to ask questions, switch between **Current Context** and **Entire Memora**, or run management commands (create collections, add notes, mark completed, find related items, or remove items with confirmation).
