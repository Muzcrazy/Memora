import React, { useEffect, useState } from 'react';
import { AlertTriangle, Loader2, Plus, Sparkles, X } from 'lucide-react';
import { api } from '../api/client';
import type { CollectionItem } from '../types';

interface Props {
  open: boolean;
  onClose: () => void;
  onCaptured: (itemId: string) => void;
}

export const QuickCaptureModal: React.FC<Props> = ({ open, onClose, onCaptured }) => {
  const [url, setUrl] = useState('');
  const [note, setNote] = useState('');
  const [tagsRaw, setTagsRaw] = useState('');
  const [collectionId, setCollectionId] = useState('');
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [duplicateInfo, setDuplicateInfo] = useState<{ id: string; title: string } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    api.listCollections().then(setCollections).catch(() => {});
  }, [open]);

  useEffect(() => {
    if (!url.trim().startsWith('http')) {
      setDuplicateInfo(null);
      return;
    }
    const timer = setTimeout(() => {
      api
        .checkDuplicate(url.trim())
        .then((res) => {
          setDuplicateInfo(res.duplicate && res.existing ? res.existing : null);
        })
        .catch(() => setDuplicateInfo(null));
    }, 350);
    return () => clearTimeout(timer);
  }, [url]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!url.trim()) {
      setError('Please paste a URL to save.');
      return;
    }
    setSubmitting(true);
    try {
      const tags = tagsRaw
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const res = await api.captureResource({
        url: url.trim(),
        note: note.trim(),
        tags,
        collection_id: collectionId || null,
        allow_duplicate: true,
      });
      setUrl('');
      setNote('');
      setTagsRaw('');
      setCollectionId('');
      setDuplicateInfo(null);
      onCaptured(res.item.id);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to capture resource');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-md">
      <div className="monolith-card w-full max-w-xl p-6 md:p-7">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-gold/30 bg-gold/10 text-gold">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <h2 className="font-heading text-xl font-semibold">Quick Capture</h2>
              <p className="text-xs text-[var(--text-muted)]">
                Save any link with your personal intention
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-xl p-2 text-[var(--text-muted)] transition hover:bg-gold/10 hover:text-gold"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Resource URL *
            </label>
            <input
              type="url"
              required
              autoFocus
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://github.com/..."
              className="monolith-input w-full px-4 py-2.5 text-sm"
            />
            {duplicateInfo && (
              <div className="mt-2 flex items-center gap-2 rounded-xl border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-xs text-amber-300">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                <span className="truncate">
                  Already saved as “{duplicateInfo.title}”. Submitting will save a new entry.
                </span>
              </div>
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Why are you saving this? (Personal Note)
            </label>
            <textarea
              rows={3}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="e.g., Clone this repo for Mitra's local vector search..."
              className="monolith-input w-full px-4 py-2.5 text-sm"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Tags (comma separated)
              </label>
              <input
                type="text"
                value={tagsRaw}
                onChange={(e) => setTagsRaw(e.target.value)}
                placeholder="docker, ui-inspiration, mitra"
                className="monolith-input w-full px-4 py-2.5 text-sm"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Collection (optional)
              </label>
              <select
                value={collectionId}
                onChange={(e) => setCollectionId(e.target.value)}
                className="monolith-input w-full px-4 py-2.5 text-sm"
              >
                <option value="">None</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-400">
              {error}
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="monolith-btn-ghost px-4 py-2.5 text-sm"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="monolith-btn-primary inline-flex items-center gap-2 px-5 py-2.5 text-sm disabled:opacity-60"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
              {submitting ? 'Saving...' : 'Save to Memora'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
