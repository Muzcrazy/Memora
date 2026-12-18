import type {
  ActionItem,
  AppSettings,
  BulkCaptureResponse,
  CollectionItem,
  Conversation,
  DashboardData,
  QuickCaptureResponse,
  SavedItemDetail,
  SavedItemSummary,
} from '../types';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const storedToken = localStorage.getItem('memora-api-token');
  const authHeader: Record<string, string> = storedToken ? { 'X-Memora-Token': storedToken } : {};
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...authHeader, ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) message = String(body.detail);
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  getDashboard: () => request<DashboardData>('/api/dashboard'),

  checkDuplicate: (url: string) =>
    request<{ duplicate: boolean; existing: { id: string; title: string; url: string; created_at: string } | null }>(
      `/api/resources/check-duplicate?url=${encodeURIComponent(url)}`
    ),

  captureResource: (payload: {
    url: string;
    note: string;
    tags: string[];
    collection_id?: string | null;
    allow_duplicate?: boolean;
  }) =>
    request<QuickCaptureResponse>('/api/resources/capture', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listResources: (params: Record<string, string | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== 'all') qs.set(k, String(v));
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<SavedItemSummary[]>(`/api/resources${suffix}`);
  },

  getResource: (id: string) => request<SavedItemDetail>(`/api/resources/${id}`),

  updateResource: (
    id: string,
    payload: {
      title?: string;
      category?: string;
      is_finished?: boolean;
      is_archived?: boolean;
      user_note?: string;
      tags?: string[];
    }
  ) =>
    request<SavedItemDetail>(`/api/resources/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  reprocessResource: (id: string) =>
    request<SavedItemDetail>(`/api/resources/${id}/reprocess`, { method: 'POST' }),

  deleteResource: (id: string) =>
    request<void>(`/api/resources/${id}`, { method: 'DELETE' }),

  createActionItem: (itemId: string, title: string) =>
    request<ActionItem>(`/api/resources/${itemId}/actions`, {
      method: 'POST',
      body: JSON.stringify({ title }),
    }),

  updateActionItem: (itemId: string, actionId: string, payload: { title?: string; is_completed?: boolean }) =>
    request<ActionItem>(`/api/resources/${itemId}/actions/${actionId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteActionItem: (itemId: string, actionId: string) =>
    request<void>(`/api/resources/${itemId}/actions/${actionId}`, { method: 'DELETE' }),

  listCollections: () => request<CollectionItem[]>('/api/collections'),

  getCollection: (id: string) => request<CollectionItem>(`/api/collections/${id}`),

  createCollection: (payload: { name: string; description?: string; color?: string }) =>
    request<CollectionItem>('/api/collections', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateCollection: (id: string, payload: { name?: string; description?: string; color?: string }) =>
    request<CollectionItem>(`/api/collections/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteCollection: (id: string) =>
    request<void>(`/api/collections/${id}`, { method: 'DELETE' }),

  addItemToCollection: (collectionId: string, itemId: string) =>
    request<CollectionItem>(`/api/collections/${collectionId}/items`, {
      method: 'POST',
      body: JSON.stringify({ item_id: itemId }),
    }),

  removeItemFromCollection: (collectionId: string, itemId: string) =>
    request<CollectionItem>(`/api/collections/${collectionId}/items/${itemId}`, {
      method: 'DELETE',
    }),

  listConversations: () => request<Conversation[]>('/api/chat/conversations'),

  deleteConversation: (id: string) =>
    request<void>(`/api/chat/conversations/${id}`, { method: 'DELETE' }),

  queryMemoryAI: (payload: {
    conversation_id?: string | null;
    message: string;
    confirm_action?: Record<string, unknown>;
    retrieval_mode?: 'auto' | 'context' | 'global';
    context_route?: string;
    context_item_id?: string | null;
    context_collection_id?: string | null;
  }) =>
    request<Conversation>('/api/chat/query', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadFiles: async (formData: FormData) => {
    const storedToken = localStorage.getItem('memora-api-token');
    const headers: Record<string, string> = storedToken ? { 'X-Memora-Token': storedToken } : {};
    const res = await fetch('/api/files/upload', {
      method: 'POST',
      headers,
      body: formData,
    });
    if (!res.ok) {
      let msg = `Upload failed (${res.status})`;
      try {
        const b = await res.json();
        if (b?.detail) msg = String(b.detail);
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    return res.json() as Promise<{
      uploaded: number;
      results: Array<{ item: SavedItemDetail; duplicate_detected: boolean }>;
    }>;
  },

  inspectLocalPath: (path: string) =>
    request<{
      resolved_path: string;
      filename: string;
      extension: string;
      file_size: number;
      sha256_hash: string;
      platform: string;
      category: string;
      duplicate: boolean;
      existing_item_id: string | null;
    }>('/api/files/inspect-path', {
      method: 'POST',
      body: JSON.stringify({ path }),
    }),

  importLocalPath: (payload: {
    path: string;
    note: string;
    tags: string[];
    collection_id?: string | null;
    allow_duplicate?: boolean;
  }) =>
    request<SavedItemDetail>('/api/files/import-path', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getSharedDirectory: () =>
    request<{
      path: string;
      exists: boolean;
      readable: boolean;
      writable: boolean;
      files: Array<{
        filename: string;
        extension: string;
        file_size: number;
        platform: string;
        category: string;
        duplicate: boolean;
      }>;
    }>('/api/files/shared-directory'),

  importSharedFiles: (payload: {
    filenames: string[];
    note: string;
    tags: string[];
    collection_id?: string | null;
    allow_duplicate?: boolean;
  }) =>
    request<{
      imported: number;
      results: Array<{ item: SavedItemDetail; duplicate_detected: boolean }>;
    }>('/api/files/import-shared', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  bulkCaptureItems: (items: Array<{
    url: string;
    note: string;
    tags: string[];
    collection_ids: string[];
    category?: string;
    title?: string;
  }>) =>
    request<BulkCaptureResponse>('/api/v1/items/bulk', {
      method: 'POST',
      body: JSON.stringify({ items }),
    }),

  getSettings: () => request<AppSettings>('/api/settings'),

  updateSettings: (payload: {
    ollama_base_url?: string;
    ollama_model?: string;
    ollama_embed_model?: string;
  }) =>
    request<AppSettings>('/api/settings', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  restoreBackup: (data: unknown) =>
    request<{ restored_items: number; restored_collections: number }>('/api/settings/restore', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  reindexSemanticIndex: () =>
    request<{ success: boolean; indexed_items: number; total_vectors: number; error: string | null }>(
      '/api/settings/reindex',
      { method: 'POST' }
    ),

  rotateApiToken: () =>
    request<{ api_token: string }>('/api/settings/rotate-token', { method: 'POST' }),
};
