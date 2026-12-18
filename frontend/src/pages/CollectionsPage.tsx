import React, { useCallback, useEffect, useState } from 'react';
import { FolderPlus, Pencil, Plus, Trash2, X } from 'lucide-react';
import { api } from '../api/client';
import type { CollectionItem, SavedItemSummary } from '../types';
import { EmptyState } from '../components/EmptyState';
import { ResourceCard } from '../components/ResourceCard';

const COLORS = ['#D8A84F', '#10B981', '#6366F1', '#EC4899', '#F59E0B', '#38BDF8'];

export const CollectionsPage: React.FC = () => {
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [selected, setSelected] = useState<CollectionItem | null>(null);
  const [allItems, setAllItems] = useState<SavedItemSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [color, setColor] = useState(COLORS[0]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [addItemId, setAddItemId] = useState('');

  const loadList = useCallback(async () => {
    try {
      const cols = await api.listCollections();
      setCollections(cols);
      if (cols.length > 0) {
        const targetId = selected?.id && cols.some((c) => c.id === selected.id) ? selected.id : cols[0].id;
        const detail = await api.getCollection(targetId);
        setSelected(detail);
      } else {
        setSelected(null);
      }
    } finally {
      setLoading(false);
    }
  }, [selected?.id]);

  useEffect(() => {
    loadList();
    api.listResources({ limit: '200' }).then(setAllItems).catch(() => {});
  }, []);

  const selectCollection = async (id: string) => {
    sessionStorage.setItem('memora-active-collection-id', id);
    const detail = await api.getCollection(id);
    setSelected(detail);
  };

  const handleSaveCollection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    if (editingId) {
      const updated = await api.updateCollection(editingId, { name: name.trim(), description: description.trim(), color });
      setEditingId(null);
      setSelected(updated);
    } else {
      const created = await api.createCollection({ name: name.trim(), description: description.trim(), color });
      setSelected(created);
    }
    setName('');
    setDescription('');
    setColor(COLORS[0]);
    const cols = await api.listCollections();
    setCollections(cols);
  };

  const handleStartEdit = (col: CollectionItem) => {
    setEditingId(col.id);
    setName(col.name);
    setDescription(col.description || '');
    setColor(col.color);
  };

  const handleDelete = async (id: string) => {
    await api.deleteCollection(id);
    if (selected?.id === id) setSelected(null);
    loadList();
  };

  const handleAddItem = async () => {
    if (!selected || !addItemId) return;
    const updated = await api.addItemToCollection(selected.id, addItemId);
    setSelected(updated);
    setAddItemId('');
    const cols = await api.listCollections();
    setCollections(cols);
  };

  const handleRemoveItem = async (itemId: string) => {
    if (!selected) return;
    const updated = await api.removeItemFromCollection(selected.id, itemId);
    setSelected(updated);
    const cols = await api.listCollections();
    setCollections(cols);
  };

  const availableToAdd = allItems.filter(
    (it) => !selected?.items.some((existing) => existing.id === it.id)
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-heading text-3xl font-bold">Collections</h1>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          Group saved resources into focused projects, topics, and reading lists.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Create/Edit & Collection List */}
        <div className="space-y-5 lg:col-span-4">
          <form onSubmit={handleSaveCollection} className="monolith-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-heading text-base font-semibold">
                {editingId ? 'Edit Collection' : 'New Collection'}
              </h2>
              {editingId && (
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(null);
                    setName('');
                    setDescription('');
                  }}
                  className="text-xs text-[var(--text-muted)] hover:text-gold"
                >
                  Cancel
                </button>
              )}
            </div>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Collection name (e.g., Mitra Project)"
              className="monolith-input w-full px-3.5 py-2 text-sm"
            />
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short description (optional)"
              className="monolith-input w-full px-3.5 py-2 text-sm"
            />
            <div className="flex items-center gap-2">
              {COLORS.map((c) => (
                <button
                  key={c}
                  type="button"
                  onClick={() => setColor(c)}
                  className={`h-6 w-6 rounded-full border-2 transition ${
                    color === c ? 'border-white scale-110' : 'border-transparent opacity-70'
                  }`}
                  style={{ backgroundColor: c }}
                />
              ))}
            </div>
            <button type="submit" className="monolith-btn-primary flex w-full items-center justify-center gap-1.5 py-2.5 text-sm">
              <FolderPlus className="h-4 w-4" />
              {editingId ? 'Update Collection' : 'Create Collection'}
            </button>
          </form>

          <div className="monolith-card p-4 space-y-2">
            {loading ? (
              <div className="h-24 animate-pulse" />
            ) : collections.length === 0 ? (
              <p className="p-2 text-xs text-[var(--text-muted)]">No collections created yet.</p>
            ) : (
              collections.map((col) => (
                <div
                  key={col.id}
                  onClick={() => selectCollection(col.id)}
                  className={`flex cursor-pointer items-center justify-between rounded-xl border px-3.5 py-2.5 transition ${
                    selected?.id === col.id
                      ? 'border-gold/50 bg-gold/10'
                      : 'border-[var(--border-subtle)] hover:border-gold/30'
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: col.color }} />
                    <span className="truncate text-sm font-medium">{col.name}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-[var(--text-muted)]">{col.item_count}</span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleStartEdit(col);
                      }}
                      className="text-[var(--text-muted)] hover:text-gold"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(col.id);
                      }}
                      className="text-[var(--text-muted)] hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right: Selected Collection Items */}
        <div className="lg:col-span-8">
          {!selected ? (
            <EmptyState
              title="Select or create a collection"
              description="Organize your saved GitHub repos, articles, and videos into dedicated collections."
            />
          ) : (
            <div className="space-y-5">
              <div className="monolith-card p-6">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <span className="h-3 w-3 rounded-full" style={{ backgroundColor: selected.color }} />
                      <h2 className="font-heading text-2xl font-bold">{selected.name}</h2>
                    </div>
                    {selected.description && (
                      <p className="mt-1 text-sm text-[var(--text-muted)]">{selected.description}</p>
                    )}
                  </div>

                  {availableToAdd.length > 0 && (
                    <div className="flex items-center gap-2">
                      <select
                        value={addItemId}
                        onChange={(e) => setAddItemId(e.target.value)}
                        className="monolith-input max-w-[220px] px-3 py-2 text-xs"
                      >
                        <option value="">Add resource...</option>
                        {availableToAdd.map((it) => (
                          <option key={it.id} value={it.id}>
                            {it.title}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={handleAddItem}
                        disabled={!addItemId}
                        className="monolith-btn-primary p-2 disabled:opacity-50"
                      >
                        <Plus className="h-4 w-4" />
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {selected.items.length === 0 ? (
                <EmptyState
                  title="This collection is empty"
                  description="Use the dropdown above or Quick Capture to add resources to this collection."
                />
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {selected.items.map((item) => (
                    <div key={item.id} className="relative">
                      <ResourceCard item={item} />
                      <button
                        onClick={() => handleRemoveItem(item.id)}
                        title="Remove from collection"
                        className="absolute right-3 top-3 rounded-lg bg-black/70 p-1.5 text-white/70 hover:text-rose-400"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
