from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class UserNoteOut(BaseModel):
    id: str
    item_id: str
    content: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ExtractedContentOut(BaseModel):
    raw_title: Optional[str] = None
    description: Optional[str] = None
    main_text: Optional[str] = None
    author: Optional[str] = None
    site_name: Optional[str] = None
    canonical_url: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    extraction_status: str = "pending"
    error_message: Optional[str] = None
    extracted_at: Optional[datetime] = None


class AIInsightOut(BaseModel):
    summary: Optional[str] = None
    inferred_intention: Optional[str] = None
    categories: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    suggested_tags: List[str] = Field(default_factory=list)
    model_used: Optional[str] = None
    status: str = "pending"
    error_message: Optional[str] = None
    generated_at: Optional[datetime] = None


class TagOut(BaseModel):
    id: str
    name: str
    source: str = "user"


class ActionItemOut(BaseModel):
    id: str
    item_id: str
    title: str
    is_completed: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CollectionRefOut(BaseModel):
    id: str
    name: str
    color: str


class RelatedItemOut(BaseModel):
    id: str
    title: str
    url: str
    platform: str
    category: str
    relationship_type: str
    score: float


class FileAssetOut(BaseModel):
    id: str
    original_filename: str
    file_extension: str
    mime_type: str
    file_size: int
    sha256_hash: str
    has_thumbnail: bool = False
    page_count: Optional[int] = None
    ocr_applied: bool = False
    original_source_path: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class SavedItemSummaryOut(BaseModel):
    id: str
    url: str
    normalized_url: str
    title: str
    resource_type: str = "url"
    platform: str
    category: str
    thumbnail_url: Optional[str] = None
    processing_status: str
    is_finished: bool
    is_archived: bool
    created_at: datetime
    updated_at: datetime
    user_note: str = ""
    ai_summary: Optional[str] = None
    ai_intention: Optional[str] = None
    tags: List[TagOut] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    collections: List[CollectionRefOut] = Field(default_factory=list)
    file_asset: Optional[FileAssetOut] = None
    match_reason: Optional[str] = None


class SavedItemDetailOut(SavedItemSummaryOut):
    notes: List[UserNoteOut] = Field(default_factory=list)
    extracted_content: Optional[ExtractedContentOut] = None
    ai_insights: Optional[AIInsightOut] = None
    action_items: List[ActionItemOut] = Field(default_factory=list)
    related_items: List[RelatedItemOut] = Field(default_factory=list)
    duplicate_items: List[SavedItemSummaryOut] = Field(default_factory=list)


class QuickCaptureRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    note: str = ""
    tags: List[str] = Field(default_factory=list)
    collection_id: Optional[str] = None
    allow_duplicate: bool = True


class QuickCaptureResponse(BaseModel):
    item: SavedItemDetailOut
    duplicate_detected: bool = False
    existing_item_id: Optional[str] = None


class ItemUpdateRequest(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    is_finished: Optional[bool] = None
    is_archived: Optional[bool] = None
    user_note: Optional[str] = None
    tags: Optional[List[str]] = None


class ActionItemCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)


class ActionItemUpdateRequest(BaseModel):
    title: Optional[str] = None
    is_completed: Optional[bool] = None


class CollectionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    description: Optional[str] = None
    color: str = "#D8A84F"


class CollectionUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    description: Optional[str] = None
    color: Optional[str] = None


class CollectionOut(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    color: str
    item_count: int = 0
    created_at: datetime
    updated_at: datetime
    items: List[SavedItemSummaryOut] = Field(default_factory=list)


class CollectionItemModifyRequest(BaseModel):
    item_id: str


class ChatQueryRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=8000)
    confirm_action: Optional[Dict[str, Any]] = None
    retrieval_mode: str = "auto"  # auto | context | global
    context_route: Optional[str] = None
    context_item_id: Optional[str] = None
    context_collection_id: Optional[str] = None


class ChatMessageOut(BaseModel):
    id: str
    role: str
    content: str
    sources: List[SavedItemSummaryOut] = Field(default_factory=list)
    payload: Optional[Dict[str, Any]] = None
    created_at: datetime


class BulkItemIn(BaseModel):
    url: str = Field(..., min_length=1, max_length=2048)
    note: str = ""
    tags: List[str] = Field(default_factory=list)
    collection_ids: List[str] = Field(default_factory=list)
    category: Optional[str] = None
    title: Optional[str] = None


class BulkCaptureRequest(BaseModel):
    items: List[BulkItemIn] = Field(..., min_length=1, max_length=50)


class BulkItemResultOut(BaseModel):
    url: str
    status: str  # saved | duplicate | failed
    item_id: Optional[str] = None
    title: Optional[str] = None
    error: Optional[str] = None


class BulkCaptureResponse(BaseModel):
    total: int
    saved: int
    duplicates: int
    failed: int
    results: List[BulkItemResultOut] = Field(default_factory=list)


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessageOut] = Field(default_factory=list)


class DashboardOut(BaseModel):
    total_resources: int
    unfinished_count: int
    collections_count: int
    ready_count: int
    recently_saved: List[SavedItemSummaryOut]
    unfinished_items: List[SavedItemSummaryOut]
    platform_breakdown: Dict[str, int]
    recent_collections: List[CollectionOut]
    recent_activity: List[Dict[str, Any]]


class SettingsOut(BaseModel):
    app_version: str
    data_dir: str
    db_path: str
    ollama_base_url: str
    ollama_model: str
    ollama_embed_model: str
    ollama_online: bool
    available_models: List[str] = Field(default_factory=list)
    backend_healthy: bool = True
    qdrant_online: bool = False
    qdrant_path: str = ""
    qdrant_vector_count: int = 0
    api_token: str = ""
    lan_ip: Optional[str] = None


class SettingsUpdateRequest(BaseModel):
    ollama_base_url: Optional[str] = None
    ollama_model: Optional[str] = None
    ollama_embed_model: Optional[str] = None
