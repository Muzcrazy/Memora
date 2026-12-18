from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.models import Collection, CollectionItem, ItemTag, SavedItem
from app.routers.resources import get_or_create_local_user
from app.schemas import (
    CollectionCreateRequest,
    CollectionItemModifyRequest,
    CollectionOut,
    CollectionUpdateRequest,
)
from app.services.serializers import serialize_collection

router = APIRouter(prefix="/api/collections", tags=["collections"])


def _load_collection(db: Session, col_id: str) -> Collection | None:
    return db.execute(
        select(Collection)
        .options(
            selectinload(Collection.collection_items)
            .selectinload(CollectionItem.item)
            .selectinload(SavedItem.notes),
            selectinload(Collection.collection_items)
            .selectinload(CollectionItem.item)
            .selectinload(SavedItem.ai_insights),
            selectinload(Collection.collection_items)
            .selectinload(CollectionItem.item)
            .selectinload(SavedItem.item_tags)
            .selectinload(ItemTag.tag),
            selectinload(Collection.collection_items)
            .selectinload(CollectionItem.item)
            .selectinload(SavedItem.collection_items)
            .selectinload(CollectionItem.collection),
        )
        .where(Collection.id == col_id)
    ).scalar_one_or_none()


@router.get("", response_model=List[CollectionOut])
def list_collections(db: Session = Depends(get_db)) -> List[CollectionOut]:
    cols = db.execute(
        select(Collection)
        .options(selectinload(Collection.collection_items))
        .order_by(Collection.updated_at.desc())
    ).scalars().all()
    return [serialize_collection(c, include_items=False) for c in cols]


@router.post("", response_model=CollectionOut, status_code=201)
def create_collection(
    payload: CollectionCreateRequest,
    db: Session = Depends(get_db),
) -> CollectionOut:
    user = get_or_create_local_user(db)
    col = Collection(
        user_id=user.id,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        color=payload.color or "#D8A84F",
    )
    db.add(col)
    db.commit()
    loaded = _load_collection(db, col.id)
    assert loaded is not None
    return serialize_collection(loaded, include_items=True)


@router.get("/{collection_id}", response_model=CollectionOut)
def get_collection(collection_id: str, db: Session = Depends(get_db)) -> CollectionOut:
    col = _load_collection(db, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
    return serialize_collection(col, include_items=True)


@router.patch("/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: str,
    payload: CollectionUpdateRequest,
    db: Session = Depends(get_db),
) -> CollectionOut:
    col = _load_collection(db, collection_id)
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
    if payload.name is not None:
        col.name = payload.name.strip()
    if payload.description is not None:
        col.description = payload.description.strip() or None
    if payload.color is not None:
        col.color = payload.color
    db.commit()
    loaded = _load_collection(db, col.id)
    assert loaded is not None
    return serialize_collection(loaded, include_items=True)


@router.delete("/{collection_id}", status_code=204)
def delete_collection(collection_id: str, db: Session = Depends(get_db)) -> None:
    col = db.execute(select(Collection).where(Collection.id == collection_id)).scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
    db.delete(col)
    db.commit()


@router.post("/{collection_id}/items", response_model=CollectionOut)
def add_item_to_collection(
    collection_id: str,
    payload: CollectionItemModifyRequest,
    db: Session = Depends(get_db),
) -> CollectionOut:
    col = db.execute(select(Collection).where(Collection.id == collection_id)).scalar_one_or_none()
    if not col:
        raise HTTPException(status_code=404, detail="Collection not found")
    item = db.execute(select(SavedItem).where(SavedItem.id == payload.item_id)).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Resource not found")
    exists = db.execute(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id,
            CollectionItem.item_id == payload.item_id,
        )
    ).scalar_one_or_none()
    if not exists:
        db.add(CollectionItem(collection_id=collection_id, item_id=payload.item_id))
        db.commit()
    loaded = _load_collection(db, collection_id)
    assert loaded is not None
    return serialize_collection(loaded, include_items=True)


@router.delete("/{collection_id}/items/{item_id}", response_model=CollectionOut)
def remove_item_from_collection(
    collection_id: str,
    item_id: str,
    db: Session = Depends(get_db),
) -> CollectionOut:
    link = db.execute(
        select(CollectionItem).where(
            CollectionItem.collection_id == collection_id,
            CollectionItem.item_id == item_id,
        )
    ).scalar_one_or_none()
    if link:
        db.delete(link)
        db.commit()
    loaded = _load_collection(db, collection_id)
    if not loaded:
        raise HTTPException(status_code=404, detail="Collection not found")
    return serialize_collection(loaded, include_items=True)
