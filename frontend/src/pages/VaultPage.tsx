import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Copy, LayoutGrid, List, Search } from 'lucide-react';
import { api } from '../api/client';
import type { SavedItemSummary } from '../types';
import { EmptyState } from '../components/EmptyState';
import { ResourceCard } from '../components/ResourceCard';

const PLATFORMS = ['all', 'github', 'youtube', 'instagram', 'linkedin', 'docs', 'tool', 'article', 'website', 'pdf', 'image', 'document', 'spreadsheet', 'code'];
const STATUSES = ['all', 'ready', 'partial', 'pending', 'processing', 'failed'];
const RESOURCE_TYPES = ['all', 'url', 'file'];
const FILE_EXTENSIONS = ['all', '.pdf', '.png', '.jpg', '.webp', '.docx', '.csv', '.xlsx', '.md', '.txt', '.json', '.py', '.ts'];

export const VaultPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState<SavedItemSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const [q, setQ] = useState('');
  const [resourceType, setResourceType] = useState('all');
  const [fileExtension, setFileExtension] = useState('all');
  const [platform, setPlatform] = useState('all');
  const [category, setCategory] = useState('all');
  const [status, setStatus] = useState('all');
  const [unfinishedOnly, setUnfinishedOnly] = useState(searchParams.get('unfinished') === 'true');
  const [dateFrom, setDateFrom] = useState('');
  const [sort, setSort] = useState('newest');
  const [view, setView] = useState<'grid' | 'list'>('grid');
  const [duplicatesOnly, setDuplicatesOnly] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.listResources({
        q: q.trim() || undefined,
        resource_type: resourceType,
        file_extension: fileExtension,
        platform,
        category,
        status,
        unfinished_only: unfinishedOnly || undefined,
        date_from: dateFrom ? new Date(dateFrom).toISOString() : undefined,
        sort,
      });
      setItems(res);
    } finally {
      setLoading(false);
    }
  }, [q, resourceType, fileExtension, platform, category, status, unfinishedOnly, dateFrom, sort]);

  useEffect(() => {
    const t = setTimeout(load, 180);
    return () => clearTimeout(t);
  }, [load]);

  const categories = useMemo(() => {
    const set = new Set<string>(['all']);
    items.forEach((i) => {
      if (i.category) set.add(i.category);
    });
    return Array.from(set);
  }, [items]);

  const duplicateUrls = useMemo(() => {
    const counts: Record<string, number> = {};
    items.forEach((i) => {
      counts[i.normalized_url] = (counts[i.normalized_url] || 0) + 1;
    });
    return new Set(Object.keys(counts).filter((k) => counts[k] > 1));
  }, [items]);

  const displayedItems = useMemo(() => {
    if (!duplicatesOnly) return items;
    return items.filter((i) => duplicateUrls.has(i.normalized_url));
  }, [items, duplicatesOnly, duplicateUrls]);

  const handleToggleFinished = async (item: SavedItemSummary) => {
    await api.updateResource(item.id, { is_finished: !item.is_finished });
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-heading text-3xl font-bold">My Vault</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Search, filter, and organize every saved resource.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {duplicateUrls.size > 0 && (
            <button
              onClick={() => setDuplicatesOnly((d) => !d)}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-medium transition ${
                duplicatesOnly
                  ? 'border-amber-400/50 bg-amber-400/15 text-amber-300'
                  : 'border-[var(--border-subtle)] text-[var(--text-muted)] hover:border-gold/40'
              }`}
            >
              <Copy className="h-3.5 w-3.5" />
              Duplicates ({duplicateUrls.size})
            </button>
          )}
          <div className="flex rounded-xl border border-[var(--border-subtle)] p-1">
            <button
              onClick={() => setView('grid')}
              className={`rounded-lg p-1.5 ${view === 'grid' ? 'bg-gold/15 text-gold' : 'text-[var(--text-muted)]'}`}
              title="Grid view"
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
            <button
              onClick={() => setView('list')}
              className={`rounded-lg p-1.5 ${view === 'list' ? 'bg-gold/15 text-gold' : 'text-[var(--text-muted)]'}`}
              title="List view"
            >
              <List className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Filters Bar */}
      <div className="monolith-card p-4 space-y-3">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-[var(--text-muted)]" />
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search titles, notes, summaries, tags, URLs..."
              className="monolith-input w-full py-2.5 pl-10 pr-4 text-sm"
            />
          </div>

          <select
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            className="monolith-input px-3 py-2.5 text-sm md:col-span-2"
          >
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>
                {p === 'all' ? 'All Platforms' : p}
              </option>
            ))}
          </select>

          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="monolith-input px-3 py-2.5 text-sm md:col-span-2"
          >
            {categories.map((c) => (
              <option key={c} value={c}>
                {c === 'all' ? 'All Categories' : c}
              </option>
            ))}
          </select>

          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="monolith-input px-3 py-2.5 text-sm md:col-span-1"
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s === 'all' ? 'Status' : s}
              </option>
            ))}
          </select>

          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="monolith-input px-3 py-2.5 text-sm md:col-span-2"
          >
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="title">Title (A–Z)</option>
            <option value="relevance">Relevance</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--text-muted)]">
          <select
            value={resourceType}
            onChange={(e) => setResourceType(e.target.value)}
            className="monolith-input px-2.5 py-1 text-xs"
          >
            {RESOURCE_TYPES.map((rt) => (
              <option key={rt} value={rt}>
                {rt === 'all' ? 'All Types (URLs + Files)' : rt === 'url' ? 'Websites Only' : 'Files Only'}
              </option>
            ))}
          </select>
          <select
            value={fileExtension}
            onChange={(e) => setFileExtension(e.target.value)}
            className="monolith-input px-2.5 py-1 text-xs"
          >
            {FILE_EXTENSIONS.map((ext) => (
              <option key={ext} value={ext}>
                {ext === 'all' ? 'All Extensions' : ext}
              </option>
            ))}
          </select>
          <label className="inline-flex cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={unfinishedOnly}
              onChange={(e) => setUnfinishedOnly(e.target.checked)}
              className="accent-[#D8A84F]"
            />
            Unfinished only
          </label>
          <div className="flex items-center gap-2">
            <span>From date:</span>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="monolith-input px-2.5 py-1 text-xs"
            />
          </div>
        </div>
      </div>

      {/* Results */}
      {loading ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="monolith-card h-56 animate-pulse" />
          ))}
        </div>
      ) : displayedItems.length === 0 ? (
        <EmptyState
          title="No matching resources"
          description="Try clearing some filters or capture a new resource into your vault."
          actionLabel="Add Resource"
          onAction={() => window.dispatchEvent(new CustomEvent('memora:open-capture'))}
        />
      ) : view === 'grid' ? (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {displayedItems.map((item) => (
            <ResourceCard key={item.id} item={item} view="grid" onToggleFinished={handleToggleFinished} />
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          {displayedItems.map((item) => (
            <ResourceCard key={item.id} item={item} view="list" onToggleFinished={handleToggleFinished} />
          ))}
        </div>
      )}
    </div>
  );
};
