from __future__ import annotations

import re
import shutil
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import Collection, CollectionItem, ItemTag, SavedItem, UserNote
from app.security import UnsafeURLError, normalize_url, validate_public_target
from app.services.intent_router import classify_intent, extract_urls_with_descriptions
from app.services.ollama_client import check_ollama_status, generate_chat_answer
from app.services.platform import default_category_for_platform, detect_platform
from app.services.search import HybridMatch, hybrid_search_items, sync_item_fts
from app.services.vector_store import get_vector_store

STOP_WORDS = {
    "did", "i", "save", "saved", "anything", "about", "show", "me", "the", "to", "a", "an",
    "what", "find", "that", "for", "my", "related", "in", "on", "of", "and", "or", "is",
    "are", "was", "were", "with", "resources", "resource", "projects", "project", "website",
    "websites", "links", "link", "items", "item", "wanted", "want", "please", "can", "you",
}

PLATFORM_HINTS = {
    "github": "github",
    "repo": "github",
    "repos": "github",
    "repository": "github",
    "youtube": "youtube",
    "video": "youtube",
    "videos": "youtube",
    "instagram": "instagram",
    "reel": "instagram",
    "reels": "instagram",
    "linkedin": "linkedin",
    "docs": "docs",
    "documentation": "docs",
    "article": "article",
    "articles": "article",
}


def _extract_query_intent(message: str) -> Tuple[Optional[str], bool, str]:
    low = message.lower()
    platform: Optional[str] = None
    for word, plat in PLATFORM_HINTS.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            platform = plat
            break

    unfinished_only = any(
        kw in low for kw in ["unfinished", "incomplete", "not finished", "pending", "todo"]
    )

    tokens = [
        t for t in re.findall(r"[A-Za-z0-9_.\-]+", low)
        if t not in STOP_WORDS and t not in PLATFORM_HINTS and t not in {"unfinished", "incomplete"}
    ]
    keyword_query = " ".join(tokens)
    return platform, unfinished_only, keyword_query


def _format_context_for_llm(matches: List[HybridMatch]) -> str:
    blocks = []
    for idx, m in enumerate(matches[:10], start=1):
        it = m.item
        note = it.notes[0].content if it.notes else ""
        summary = it.ai_insights.summary if it.ai_insights and it.ai_insights.summary else ""
        intention = it.ai_insights.inferred_intention if it.ai_insights and it.ai_insights.inferred_intention else ""
        extracted = (it.extracted_content.main_text or "")[:1800] if it.extracted_content else ""
        tags = ", ".join(t.tag.name for t in it.item_tags if t.tag)
        reason = ", ".join(m.reasons) if m.reasons else "database match"
        blocks.append(
            f"[{idx}] Title: {it.title or it.url}\n"
            f"    Type: {getattr(it, 'resource_type', 'url')} | URL/Ref: {it.url}\n"
            f"    Matched via: {reason}\n"
            f"    Platform: {it.platform} | Category: {it.category} | Finished: {it.is_finished}\n"
            f"    User Note: {note or '(none)'}\n"
            f"    AI Summary: {summary or '(none)'}\n"
            f"    AI Intention: {intention or '(none)'}\n"
            f"    Extracted Content Excerpt: {extracted or '(none)'}\n"
            f"    Tags: {tags or '(none)'}"
        )
    return "\n\n".join(blocks)


def _build_capture_preview(db: Session, message: str) -> Tuple[str, Dict[str, Any]]:
    entries = extract_urls_with_descriptions(message)
    preview_items: List[Dict[str, Any]] = []

    for entry in entries:
        valid = True
        validation_error: Optional[str] = None
        norm_url = entry.url
        try:
            validated = validate_public_target(entry.url)
            norm_url = normalize_url(validated)
        except UnsafeURLError as exc:
            valid = False
            validation_error = str(exc)

        platform = detect_platform(entry.url)
        category = default_category_for_platform(platform)

        existing = None
        if valid:
            existing = db.execute(
                select(SavedItem)
                .where(SavedItem.normalized_url == norm_url)
                .order_by(SavedItem.created_at.desc())
            ).scalar_one_or_none()

        suggested_tags = [platform] if platform not in {"other", "website"} else []
        preview_items.append(
            {
                "url": entry.url,
                "title": existing.title if existing else entry.suggested_title,
                "platform": platform,
                "note": entry.note,
                "category": category,
                "tags": suggested_tags,
                "ai_summary": "AI enrichment pending (generated locally when Ollama is online).",
                "duplicate": existing is not None,
                "existing_item_id": existing.id if existing else None,
                "extraction_status": "invalid" if not valid else "ready",
                "error": validation_error,
                "selected": valid and existing is None,
            }
        )

    dup_count = sum(1 for p in preview_items if p["duplicate"])
    msg = (
        f"I detected **{len(preview_items)}** resource(s) ready to review"
        + (f" ({dup_count} already in your vault)" if dup_count else "")
        + ". Review, edit notes or tags if needed, and click **SAVE SELECTED** to commit them."
    )
    return msg, {"type": "capture_preview", "items": preview_items}


async def _handle_manage_intent(
    db: Session,
    *,
    user_id: str,
    query: str,
) -> Tuple[str, List[Tuple[SavedItem, str]], Optional[Dict[str, Any]]]:
    low = query.lower()

    col_match = re.search(
        r"(?:create|new)\s+(?:a\s+)?collection\s+(?:called\s+|named\s+)?[\"']?([^\"'\n]+)[\"']?",
        query,
        re.IGNORECASE,
    )
    if col_match:
        col_name = col_match.group(1).strip().rstrip(".")[:150]
        existing = db.execute(select(Collection).where(Collection.name == col_name)).scalar_one_or_none()
        if existing:
            return f"Collection **{existing.name}** already exists (`{existing.id}`).", [], None
        col = Collection(user_id=user_id, name=col_name, color="#D8A84F")
        db.add(col)
        db.commit()
        return (
            f"Created collection **{col.name}**.",
            [],
            {"type": "collection_created", "collection_id": col.id, "name": col.name},
        )

    if re.search(r"\bmark\b.*\b(completed|finished|done)\b", low):
        target_q = re.sub(r"\b(mark|as|completed|finished|done|resource|item|the|this)\b", " ", low).strip()
        matches = await hybrid_search_items(db, q=target_q or None, limit=5)
        if not matches:
            return "I couldn't find a saved resource matching that request to mark as completed.", [], None
        if len(matches) > 1 and matches[0].score < 0.03:
            names = "\n".join(f"- **{m.item.title}**" for m in matches[:4])
            return (
                f"Which resource did you want to mark as completed?\n\n{names}",
                [(m.item, "candidate") for m in matches[:4]],
                None,
            )
        item = matches[0].item
        item.is_finished = True
        db.commit()
        await get_vector_store().index_item(db, item.id)
        return f"Marked **{item.title}** as completed.", [(item, "marked completed")], None

    if "related" in low:
        target_q = re.sub(r"\b(find|related|saved|resources?|items?|to|for|my)\b", " ", low).strip()
        matches = await hybrid_search_items(db, q=target_q or query, limit=6)
        if not matches:
            return "No related saved resources were found in your vault.", [], None
        sources = [(m.item, ", ".join(m.reasons) if m.reasons else "related") for m in matches]
        lines = ["Here are the related saved resources from your vault:"]
        for it, reason in sources:
            lines.append(f"- **{it.title}** ({it.platform}) — _{reason}_")
        return "\n".join(lines), sources, None

    add_col_match = re.search(
        r"add\s+.*?\s+to\s+(?:collection\s+)?[\"']?([^\"'\n]+)[\"']?",
        query,
        re.IGNORECASE,
    )
    if add_col_match:
        col_name = add_col_match.group(1).strip().rstrip(".")
        col = db.execute(select(Collection).where(Collection.name.ilike(f"%{col_name}%"))).scalar_one_or_none()
        if not col:
            return f"Collection **{col_name}** was not found. Create it first or check the exact name.", [], None
        matches = await hybrid_search_items(db, q=query, limit=3)
        if not matches:
            return f"Found collection **{col.name}**, but couldn't identify which resource(s) to add.", [], None
        added_names = []
        for m in matches[:1]:
            exists = db.execute(
                select(CollectionItem).where(
                    CollectionItem.collection_id == col.id,
                    CollectionItem.item_id == m.item.id,
                )
            ).scalar_one_or_none()
            if not exists:
                db.add(CollectionItem(collection_id=col.id, item_id=m.item.id))
            added_names.append(m.item.title)
        db.commit()
        return (
            f"Added **{', '.join(added_names)}** to collection **{col.name}**.",
            [(m.item, f"added to {col.name}") for m in matches[:1]],
            None,
        )

    return "Tell me which collection to create, which resource to mark completed, or what related items to find.", [], None


async def _handle_update_note(db: Session, query: str) -> Tuple[str, List[Tuple[SavedItem, str]], Optional[Dict[str, Any]]]:
    m = re.search(
        r"(?:add|append|update)\s+(?:a\s+|another\s+)?(?:personal\s+)?note\s+[\"']?(.+?)[\"']?\s+to\s+(.+)$",
        query,
        re.IGNORECASE,
    )
    if not m:
        return "To add a note, try: `Add note \"Great architecture\" to FastAPI`.", [], None
    note_text = m.group(1).strip()
    target_q = m.group(2).strip()
    matches = await hybrid_search_items(db, q=target_q, limit=3)
    if not matches:
        return f"I couldn't find a saved resource matching **{target_q}**.", [], None
    item = matches[0].item
    if item.notes:
        existing = item.notes[0].content
        item.notes[0].content = f"{existing}\n{note_text}".strip()
    else:
        db.add(UserNote(item_id=item.id, content=note_text))
    db.commit()
    sync_item_fts(db, item.id)
    await get_vector_store().index_item(db, item.id)
    return f"Updated personal note on **{item.title}**.", [(item, "note updated")], None


async def _handle_delete_intent(db: Session, query: str) -> Tuple[str, List[Tuple[SavedItem, str]], Optional[Dict[str, Any]]]:
    target_q = re.sub(
        r"\b(remove|delete|this|saved|resource|item|from|my|vault)\b",
        " ",
        query,
        flags=re.IGNORECASE,
    ).strip()
    matches = await hybrid_search_items(db, q=target_q or query, limit=3)
    if not matches:
        return "I couldn't find a saved resource matching that name to remove.", [], None
    item = matches[0].item
    return (
        f"Please confirm you want to permanently remove **{item.title}** (`{item.url}`) from your vault.",
        [(item, "pending removal")],
        {"type": "confirm_delete", "item_id": item.id, "title": item.title, "url": item.url},
    )


async def execute_confirmed_action(
    db: Session, confirm_action: Dict[str, Any]
) -> Tuple[str, Optional[Dict[str, Any]]]:
    action_type = confirm_action.get("type")
    if action_type == "delete_item":
        item_id = str(confirm_action.get("item_id") or "")
        item = db.execute(select(SavedItem).where(SavedItem.id == item_id)).scalar_one_or_none()
        if not item:
            return "That resource was already removed or not found.", None
        title = item.title
        is_file = getattr(item, "resource_type", "url") == "file"
        db.delete(item)
        db.commit()
        sync_item_fts(db, item_id)
        get_vector_store().delete_item_vectors(item_id)
        if is_file:
            shutil.rmtree(settings.resolved_files_dir() / item_id, ignore_errors=True)
        return (
            f"Removed **{title}** from your vault and cleared its semantic vectors.",
            {"type": "delete_completed", "item_id": item_id},
        )
    return "Unknown action.", None


async def answer_memory_query(
    db: Session,
    *,
    user_id: str,
    query: str,
    history: List[dict],
    retrieval_mode: str = "auto",
    context_route: Optional[str] = None,
    context_item_id: Optional[str] = None,
    context_collection_id: Optional[str] = None,
) -> Tuple[str, List[Tuple[SavedItem, str]], Optional[Dict[str, Any]]]:
    low_q = query.strip().lower()

    # Settings / system health awareness
    if ("ollama" in low_q and any(w in low_q for w in ["running", "online", "status", "available"])) or (
        context_route == "/settings" and "status" in low_q
    ):
        online, models = await check_ollama_status()
        q_stat = get_vector_store().get_status()
        model_list = ", ".join(models) if models else "none"
        return (
            f"**System Status:**\n"
            f"- **Ollama:** {'Online' if online else 'Offline'} (Models: {model_list})\n"
            f"- **Qdrant Vector Index:** {'Ready' if q_stat.get('qdrant_online') else 'Unavailable'} ({q_stat.get('vector_count', 0)} vectors)\n"
            f"- **Database:** SQLite WAL + FTS5 Active",
            [],
            None,
        )

    intent = classify_intent(query)

    if intent in {"CAPTURE", "CAPTURE_SINGLE"}:
        msg, payload = _build_capture_preview(db, query)
        return msg, [], payload

    if intent == "MANAGE":
        return await _handle_manage_intent(db, user_id=user_id, query=query)

    if intent == "UPDATE":
        return await _handle_update_note(db, query)

    if intent == "DELETE":
        return await _handle_delete_intent(db, query)

    # Context-specific retrieval mode (Current Resource or Current Collection)
    use_context = retrieval_mode == "context" or (
        retrieval_mode == "auto" and bool(context_item_id or context_collection_id)
    )
    if use_context and context_item_id:
        ctx_item = db.execute(
            select(SavedItem)
            .options(
                selectinload(SavedItem.notes),
                selectinload(SavedItem.extracted_content),
                selectinload(SavedItem.ai_insights),
                selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
                selectinload(SavedItem.collection_items).selectinload(CollectionItem.collection),
                selectinload(SavedItem.file_asset),
            )
            .where(SavedItem.id == context_item_id)
        ).scalar_one_or_none()
        if ctx_item:
            matches = [HybridMatch(item=ctx_item, score=1.0, reasons=["current resource context"])]
            context = _format_context_for_llm(matches)
            llm_answer, _m, _e = await generate_chat_answer(
                query=query, retrieved_context=context, history=history
            )
            sources = [(ctx_item, "current resource context")]
            if llm_answer:
                return llm_answer, sources, None
            note = ctx_item.notes[0].content if ctx_item.notes else ""
            excerpt = (ctx_item.extracted_content.main_text or "")[:500] if ctx_item.extracted_content else ""
            return (
                f"**{ctx_item.title}** ({ctx_item.platform}) — Current Resource Context (Ollama offline):\n"
                + (f"\n- **Note:** {note}" if note else "")
                + (f"\n- **Extracted Excerpt:** {excerpt}" if excerpt else ""),
                sources,
                None,
            )

    if use_context and context_collection_id:
        col = db.execute(
            select(Collection)
            .options(
                selectinload(Collection.collection_items)
                .selectinload(CollectionItem.item)
                .selectinload(SavedItem.notes),
                selectinload(Collection.collection_items)
                .selectinload(CollectionItem.item)
                .selectinload(SavedItem.extracted_content),
                selectinload(Collection.collection_items)
                .selectinload(CollectionItem.item)
                .selectinload(SavedItem.ai_insights),
                selectinload(Collection.collection_items)
                .selectinload(CollectionItem.item)
                .selectinload(SavedItem.item_tags)
                .selectinload(ItemTag.tag),
                selectinload(Collection.collection_items)
                .selectinload(CollectionItem.item)
                .selectinload(SavedItem.file_asset),
            )
            .where(Collection.id == context_collection_id)
        ).scalar_one_or_none()
        if col and col.collection_items:
            col_items = [ci.item for ci in col.collection_items if ci.item]
            matches = [
                HybridMatch(item=it, score=1.0, reasons=[f"collection: {col.name}"])
                for it in col_items[:12]
            ]
            context = _format_context_for_llm(matches)
            llm_answer, _m, _e = await generate_chat_answer(
                query=query, retrieved_context=context, history=history
            )
            sources = [(it, f"collection: {col.name}") for it in col_items[:6]]
            if llm_answer:
                return llm_answer, sources, None
            lines = [f"Found **{len(col_items)}** resource(s) in collection **{col.name}** (Ollama offline):"]
            for it in col_items[:6]:
                lines.append(f"- **{it.title}** ({it.platform})")
            return "\n".join(lines), sources, None

    if intent == "GENERAL":
        matches = await hybrid_search_items(db, q=query, limit=5)
        context = _format_context_for_llm(matches) if matches else "(No matching saved resources in vault)"
        llm_answer, _model, _err = await generate_chat_answer(
            query=query,
            retrieved_context=context,
            history=history,
        )
        if llm_answer:
            sources = [(m.item, ", ".join(m.reasons)) for m in matches[:4]]
            return llm_answer, sources, None
        online, _ = await check_ollama_status()
        if not online:
            return (
                "Ollama is currently offline, so I cannot generate a general explanation right now. "
                "No resources were added to your vault.",
                [],
                None,
            )

    platform, unfinished_only, keyword_query = _extract_query_intent(query)
    effective_query = keyword_query or query

    matches = await hybrid_search_items(
        db,
        q=effective_query,
        platform=platform,
        unfinished_only=unfinished_only,
        limit=12,
    )

    if not matches and platform:
        matches = await hybrid_search_items(db, q=effective_query, limit=12)

    if not matches and unfinished_only:
        matches = await hybrid_search_items(db, unfinished_only=True, limit=12)

    if not matches:
        return (
            "I searched your Memora vault (both keyword and semantic indexes) and found no saved resources matching your query. "
            "Try saving a resource first or using different keywords.",
            [],
            None,
        )

    context = _format_context_for_llm(matches)
    llm_answer, _model, _err = await generate_chat_answer(
        query=query,
        retrieved_context=context,
        history=history,
    )

    top_sources: List[Tuple[SavedItem, str]] = [
        (m.item, ", ".join(m.reasons) if m.reasons else "database match")
        for m in matches[:6]
    ]

    if llm_answer:
        return llm_answer, top_sources, None

    lines = [
        f"Found **{len(matches)}** matching resource(s) in your Memora vault (Ollama is offline, showing direct retrieval matches):"
    ]
    for it, reason in top_sources:
        note = it.notes[0].content if it.notes else ""
        note_part = f' — Note: "{note[:120]}"' if note else ""
        lines.append(f"- **{it.title or it.url}** ({it.platform}) — _{reason}_{note_part}")
    return "\n".join(lines), top_sources, None
