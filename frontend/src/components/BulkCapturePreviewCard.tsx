import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Loader2,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import type { BulkCaptureResponse, CapturePreviewItem, CollectionItem } from '../types';
import { PlatformBadge } from './PlatformBadge';

interface Props {
  initialItems: CapturePreviewItem[];
}

export const BulkCapturePreviewCard: React.FC<Props> = ({ initialItems }) => {
  const [items, setItems] = useState<CapturePreviewItem[]>(initialItems);
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [collectionId, setCollectionId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [result, setResult] = useState<BulkCaptureResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listCollections().then(setCollections).catch(() => {});
  }, []);

  if (cancelled) {
    return (
      <div className="mt-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-4 py-3 text-xs text-[var(--text-muted)]">
        Bulk capture cancelled. No resources were saved.
      </div>
    );
  }

  if (result) {
    return (
      <div className="mt-3 rounded-2xl border border-gold/35 bg-[var(--bg-card)] p-4 space-y-3">
        <div className="flex items-center gap-2 text-sm font-heading font-semibold text-gold">
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
          <span>
            {result.total} resources processed: {result.saved} saved successfully.{' '}
            {result.duplicates > 0 ? `${result.duplicates} already existed.` : ''}{' '}
            {result.failed > 0 ? `${result.failed} failed.` : ''}
          </span>
        </div>
        <div className="space-y-2">
          {result.results.map((r, idx) => (
            <div
              key={`${r.url}-${idx}`}
              className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] px-3 py-2 text-xs"
            >
              <div className="min-w-0 flex-1">
                <p className="truncate font-medium">{r.title || r.url}</p>
                <p className="truncate font-mono text-[11px] text-[var(--text-muted)]">{r.url}</p>
                {r.error && <p className="text-rose-400">{r.error}</p>}
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <span
                  className={`rounded-full px-2 py-0.5 font-mono text-[10px] uppercase ${
                    r.status === 'saved'
                      ? 'bg-emerald-500/15 text-emerald-400'
                      : r.status === 'duplicate'
                      ? 'bg-amber-400/15 text-amber-300'
                      : 'bg-rose-500/15 text-rose-400'
                  }`}
                >
                  {r.status}
                </span>
                {r.item_id && (
                  <Link
                    to={`/resources/${r.item_id}`}
                    className="text-gold hover:underline"
                  >
                    Open
                  </Link>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  const selectedCount = items.filter((i) => i.selected && i.extraction_status !== 'invalid').length;

  const updateItem = (index: number, patch: Partial<CapturePreviewItem>) => {
    setItems((prev) => prev.map((it, idx) => (idx === index ? { ...it, ...patch } : it)));
  };

  const removeItem = (index: number) => {
    setItems((prev) => prev.filter((_, idx) => idx !== index));
  };

  const selectAll = (val: boolean) => {
    setItems((prev) =>
      prev.map((it) => ({
        ...it,
        selected: it.extraction_status === 'invalid' ? false : val,
      }))
    );
  };

  const handleSaveSelected = async () => {
    const toSave = items.filter((i) => i.selected && i.extraction_status !== 'invalid');
    if (toSave.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.bulkCaptureItems(
        toSave.map((it) => ({
          url: it.url,
          note: it.note,
          tags: it.tags,
          collection_ids: collectionId ? [collectionId] : [],
          category: it.category,
          title: it.title,
        }))
      );
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Bulk capture failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mt-3 w-full max-w-3xl rounded-2xl border border-gold/30 bg-[var(--bg-card)] p-4 space-y-4">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-3">
        <div className="flex items-center gap-2 text-xs">
          <button
            type="button"
            onClick={() => selectAll(true)}
            className="monolith-btn-ghost px-2.5 py-1"
          >
            Select all
          </button>
          <button
            type="button"
            onClick={() => selectAll(false)}
            className="monolith-btn-ghost px-2.5 py-1"
          >
            Deselect all
          </button>
          <span className="font-mono text-[var(--text-muted)]">
            {selectedCount}/{items.length} selected
          </span>
        </div>

        <select
          value={collectionId}
          onChange={(e) => setCollectionId(e.target.value)}
          className="monolith-input px-3 py-1.5 text-xs"
        >
          <option value="">Collection (optional)</option>
          {collections.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </div>

      {/* Preview Cards */}
      <div className="space-y-3 max-h-[420px] overflow-y-auto pr-1">
        {items.map((item, idx) => (
          <div
            key={`${item.url}-${idx}`}
            className={`rounded-xl border p-3.5 space-y-2.5 transition ${
              item.selected
                ? 'border-gold/40 bg-gold/5'
                : 'border-[var(--border-subtle)] opacity-75'
            }`}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-2.5 min-w-0 flex-1">
                <input
                  type="checkbox"
                  checked={item.selected}
                  disabled={item.extraction_status === 'invalid'}
                  onChange={(e) => updateItem(idx, { selected: e.target.checked })}
                  className="mt-1 accent-[#D8A84F]"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-heading text-sm font-semibold truncate">
                      {item.title}
                    </span>
                    <PlatformBadge platform={item.platform} />
                    {item.duplicate && (
                      <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/30 bg-amber-400/10 px-2 py-0.5 text-[10px] text-amber-300">
                        <AlertTriangle className="h-3 w-3" /> Duplicate
                      </span>
                    )}
                    {item.extraction_status === 'invalid' && (
                      <span className="rounded-full border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 text-[10px] text-rose-400">
                        Blocked / Invalid
                      </span>
                    )}
                  </div>
                  <a
                    href={item.url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-0.5 inline-flex items-center gap-1 truncate font-mono text-[11px] text-gold hover:underline max-w-full"
                  >
                    {item.url}
                    <ExternalLink className="h-3 w-3 shrink-0" />
                  </a>
                </div>
              </div>

              <button
                type="button"
                onClick={() => removeItem(idx)}
                title="Remove from batch"
                className="text-[var(--text-muted)] hover:text-rose-400"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>

            {item.error && <p className="text-xs text-rose-400">{item.error}</p>}

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
              <input
                type="text"
                value={item.note}
                onChange={(e) => updateItem(idx, { note: e.target.value })}
                placeholder="Personal note..."
                className="monolith-input px-3 py-1.5 text-xs sm:col-span-6"
              />
              <input
                type="text"
                value={item.category}
                onChange={(e) => updateItem(idx, { category: e.target.value })}
                placeholder="Category..."
                className="monolith-input px-3 py-1.5 text-xs sm:col-span-3"
              />
              <input
                type="text"
                value={item.tags.join(', ')}
                onChange={(e) =>
                  updateItem(idx, {
                    tags: e.target.value
                      .split(',')
                      .map((t) => t.trim())
                      .filter(Boolean),
                  })
                }
                placeholder="Tags (comma sep)..."
                className="monolith-input px-3 py-1.5 text-xs sm:col-span-3"
              />
            </div>

            <p className="text-[11px] text-[var(--text-muted)]">{item.ai_summary}</p>
          </div>
        ))}
      </div>

      {error && <p className="text-xs text-rose-400">{error}</p>}

      {/* Action Buttons */}
      <div className="flex items-center justify-end gap-2.5 border-t border-[var(--border-subtle)] pt-3">
        <button
          type="button"
          onClick={() => setCancelled(true)}
          disabled={submitting}
          className="monolith-btn-ghost px-4 py-2 text-xs font-medium"
        >
          CANCEL
        </button>
        <button
          type="button"
          onClick={handleSaveSelected}
          disabled={submitting || selectedCount === 0}
          className="monolith-btn-primary inline-flex items-center gap-1.5 px-4 py-2 text-xs disabled:opacity-50"
        >
          {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          SAVE SELECTED ({selectedCount})
        </button>
      </div>
    </div>
  );
};
