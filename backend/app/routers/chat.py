from __future__ import annotations

import json
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import CollectionItem, Conversation, ConversationMessage, ItemTag, SavedItem
from app.routers.resources import get_or_create_local_user
from app.schemas import ChatMessageOut, ChatQueryRequest, ConversationOut
from app.services.memory_ai import answer_memory_query, execute_confirmed_action
from app.services.serializers import serialize_item_summary

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _serialize_conversation(db: Session, conv: Conversation) -> ConversationOut:
    msgs_out: List[ChatMessageOut] = []
    for m in conv.messages:
        source_ids: List[str] = []
        reason_map: dict[str, str] = {}
        if m.source_item_ids_json:
            try:
                raw_sources = json.loads(m.source_item_ids_json)
                for entry in raw_sources:
                    if isinstance(entry, dict) and entry.get("id"):
                        sid = str(entry["id"])
                        source_ids.append(sid)
                        if entry.get("reason"):
                            reason_map[sid] = str(entry["reason"])
                    elif isinstance(entry, str):
                        source_ids.append(entry)
            except Exception:
                source_ids = []
        sources = []
        if source_ids:
            loaded = db.execute(
                select(SavedItem)
                .options(
                    selectinload(SavedItem.notes),
                    selectinload(SavedItem.ai_insights),
                    selectinload(SavedItem.item_tags).selectinload(ItemTag.tag),
                    selectinload(SavedItem.collection_items).selectinload(CollectionItem.collection),
                )
                .where(SavedItem.id.in_(source_ids))
            ).scalars().all()
            by_id = {it.id: it for it in loaded}
            for sid in source_ids:
                if sid in by_id:
                    dto = serialize_item_summary(by_id[sid])
                    dto.match_reason = reason_map.get(sid)
                    sources.append(dto)

        parsed_payload = None
        if m.payload_json:
            try:
                parsed_payload = json.loads(m.payload_json)
            except Exception:
                parsed_payload = None

        msgs_out.append(
            ChatMessageOut(
                id=m.id,
                role=m.role,
                content=m.content,
                sources=sources,
                payload=parsed_payload,
                created_at=m.created_at,
            )
        )

    return ConversationOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=msgs_out,
    )


@router.get("/conversations", response_model=List[ConversationOut])
def list_conversations(db: Session = Depends(get_db)) -> List[ConversationOut]:
    convs = db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .order_by(Conversation.updated_at.desc())
        .limit(30)
    ).scalars().all()
    return [_serialize_conversation(db, c) for c in convs]


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: str, db: Session = Depends(get_db)) -> None:
    conv = db.execute(select(Conversation).where(Conversation.id == conversation_id)).scalar_one_or_none()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    db.delete(conv)
    db.commit()


@router.post("/query", response_model=ConversationOut)
async def query_memory_ai(
    payload: ChatQueryRequest,
    db: Session = Depends(get_db),
) -> ConversationOut:
    user = get_or_create_local_user(db)
    conv = None
    if payload.conversation_id:
        conv = db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == payload.conversation_id)
        ).scalar_one_or_none()

    if not conv:
        title = payload.message.strip()[:80] or "Memory Search"
        conv = Conversation(user_id=user.id, title=title)
        db.add(conv)
        db.flush()

    history = [{"role": m.role, "content": m.content} for m in (conv.messages or [])]
    user_msg = ConversationMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.message.strip(),
    )
    db.add(user_msg)
    db.flush()

    if payload.confirm_action:
        answer_text, resp_payload = await execute_confirmed_action(db, payload.confirm_action)
        source_pairs = []
    else:
        answer_text, source_pairs, resp_payload = await answer_memory_query(
            db,
            user_id=user.id,
            query=payload.message.strip(),
            history=history,
            retrieval_mode=payload.retrieval_mode,
            context_route=payload.context_route,
            context_item_id=payload.context_item_id,
            context_collection_id=payload.context_collection_id,
        )

    assistant_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        content=answer_text,
        source_item_ids_json=json.dumps(
            [{"id": it.id, "reason": reason} for it, reason in source_pairs]
        ),
        payload_json=json.dumps(resp_payload) if resp_payload is not None else None,
    )
    db.add(assistant_msg)
    db.commit()

    refreshed = db.execute(
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .execution_options(populate_existing=True)
        .where(Conversation.id == conv.id)
    ).scalar_one()
    return _serialize_conversation(db, refreshed)
