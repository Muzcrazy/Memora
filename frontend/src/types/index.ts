export interface TagItem {
  id: string;
  name: string;
  source: string;
}

export interface CollectionRef {
  id: string;
  name: string;
  color: string;
}

export interface FileAssetInfo {
  id: string;
  original_filename: string;
  file_extension: string;
  mime_type: string;
  file_size: number;
  sha256_hash: string;
  has_thumbnail: boolean;
  page_count: number | null;
  ocr_applied: boolean;
  original_source_path: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface SavedItemSummary {
  id: string;
  url: string;
  normalized_url: string;
  title: string;
  resource_type: 'url' | 'file' | string;
  platform: string;
  category: string;
  thumbnail_url: string | null;
  processing_status: string;
  is_finished: boolean;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
  user_note: string;
  ai_summary: string | null;
  ai_intention: string | null;
  tags: TagItem[];
  technologies: string[];
  collections: CollectionRef[];
  file_asset?: FileAssetInfo | null;
  match_reason?: string | null;
}

export interface UserNote {
  id: string;
  item_id: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface ExtractedContent {
  raw_title: string | null;
  description: string | null;
  main_text: string | null;
  author: string | null;
  site_name: string | null;
  canonical_url: string | null;
  metadata: Record<string, unknown>;
  extraction_status: string;
  error_message: string | null;
  extracted_at: string | null;
}

export interface AIInsight {
  summary: string | null;
  inferred_intention: string | null;
  categories: string[];
  technologies: string[];
  suggested_tags: string[];
  model_used: string | null;
  status: string;
  error_message: string | null;
  generated_at: string | null;
}

export interface ActionItem {
  id: string;
  item_id: string;
  title: string;
  is_completed: boolean;
  created_at: string;
}

export interface RelatedItem {
  id: string;
  title: string;
  url: string;
  platform: string;
  category: string;
  relationship_type: string;
  score: number;
}

export interface SavedItemDetail extends SavedItemSummary {
  notes: UserNote[];
  extracted_content: ExtractedContent | null;
  ai_insights: AIInsight | null;
  action_items: ActionItem[];
  related_items: RelatedItem[];
  duplicate_items: SavedItemSummary[];
}

export interface QuickCaptureResponse {
  item: SavedItemDetail;
  duplicate_detected: boolean;
  existing_item_id: string | null;
}

export interface CollectionItem {
  id: string;
  name: string;
  description: string | null;
  color: string;
  item_count: number;
  created_at: string;
  updated_at: string;
  items: SavedItemSummary[];
}

export interface CapturePreviewItem {
  url: string;
  title: string;
  platform: string;
  note: string;
  category: string;
  tags: string[];
  ai_summary: string;
  duplicate: boolean;
  existing_item_id: string | null;
  extraction_status: string;
  error: string | null;
  selected: boolean;
}

export interface BulkItemResult {
  url: string;
  status: 'saved' | 'duplicate' | 'failed';
  item_id: string | null;
  title: string | null;
  error: string | null;
}

export interface BulkCaptureResponse {
  total: number;
  saved: number;
  duplicates: number;
  failed: number;
  results: BulkItemResult[];
}

export interface ChatMessagePayload {
  type: 'capture_preview' | 'confirm_delete' | 'delete_completed' | 'collection_created';
  items?: CapturePreviewItem[];
  item_id?: string;
  title?: string;
  url?: string;
  collection_id?: string;
  name?: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources: SavedItemSummary[];
  payload?: ChatMessagePayload | null;
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface DashboardData {
  total_resources: number;
  unfinished_count: number;
  collections_count: number;
  ready_count: number;
  recently_saved: SavedItemSummary[];
  unfinished_items: SavedItemSummary[];
  platform_breakdown: Record<string, number>;
  recent_collections: CollectionItem[];
  recent_activity: Array<{
    id: string;
    item_id: string;
    title: string;
    job_type: string;
    status: string;
    created_at: string;
  }>;
}

export interface AppSettings {
  app_version: string;
  data_dir: string;
  db_path: string;
  ollama_base_url: string;
  ollama_model: string;
  ollama_embed_model: string;
  ollama_online: boolean;
  available_models: string[];
  backend_healthy: boolean;
  qdrant_online: boolean;
  qdrant_path: string;
  qdrant_vector_count: number;
  api_token: string;
  lan_ip?: string | null;
}
