import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  Archive,
  ArrowRight,
  Clock,
  FolderKanban,
  Layers,
  Plus,
  Sparkles,
} from 'lucide-react';
import { api } from '../api/client';
import type { DashboardData, SavedItemSummary } from '../types';
import { EmptyState } from '../components/EmptyState';
import { PlatformBadge } from '../components/PlatformBadge';
import { ResourceCard } from '../components/ResourceCard';

export const DashboardPage: React.FC = () => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [quickUrl, setQuickUrl] = useState('');
  const [quickNote, setQuickNote] = useState('');
  const [saving, setSaving] = useState(false);
  const [captureError, setCaptureError] = useState<string | null>(null);
  const navigate = useNavigate();

  const load = useCallback(async () => {
    try {
      const res = await api.getDashboard();
      setData(res);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleInlineCapture = async (e: React.FormEvent) => {
    e.preventDefault();
    setCaptureError(null);
    if (!quickUrl.trim()) return;
    setSaving(true);
    try {
      const res = await api.captureResource({
        url: quickUrl.trim(),
        note: quickNote.trim(),
        tags: [],
        allow_duplicate: true,
      });
      setQuickUrl('');
      setQuickNote('');
      navigate(`/resources/${res.item.id}`);
    } catch (err) {
      setCaptureError(err instanceof Error ? err.message : 'Failed to save URL');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleFinished = async (item: SavedItemSummary) => {
    await api.updateResource(item.id, { is_finished: !item.is_finished });
    load();
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="monolith-card h-44 animate-pulse" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="monolith-card h-28 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Hero Quick Capture */}
      <section className="monolith-card relative overflow-hidden p-6 md:p-8">
        <div className="pointer-events-none absolute -right-24 -top-24 h-64 w-64 rounded-full bg-gold/10 blur-3xl" />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-xl">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-gold/30 bg-gold/10 px-3 py-1 font-mono text-xs text-gold">
              <Sparkles className="h-3.5 w-3.5" />
              Personal Internet Memory
            </span>
            <h1 className="mt-3 font-heading text-3xl font-bold tracking-tight md:text-4xl">
              Capture anything. Recall why it mattered.
            </h1>
            <p className="mt-2 text-sm text-[var(--text-muted)]">
              Paste a link, jot down your intention, and let Memora organize and index it locally on your Mac.
            </p>
          </div>

          <form onSubmit={handleInlineCapture} className="w-full max-w-lg space-y-3">
            <div className="flex flex-col gap-2.5 sm:flex-row">
              <input
                type="url"
                required
                value={quickUrl}
                onChange={(e) => setQuickUrl(e.target.value)}
                placeholder="Paste URL (GitHub, YouTube, article, docs...)"
                className="monolith-input flex-1 px-4 py-2.5 text-sm"
              />
              <button
                type="submit"
                disabled={saving}
                className="monolith-btn-primary inline-flex shrink-0 items-center justify-center gap-1.5 px-5 py-2.5 text-sm disabled:opacity-60"
              >
                <Plus className="h-4 w-4" />
                {saving ? 'Saving...' : 'Save'}
              </button>
            </div>
            <input
              type="text"
              value={quickNote}
              onChange={(e) => setQuickNote(e.target.value)}
              placeholder="Why are you saving this? (optional personal note)"
              className="monolith-input w-full px-4 py-2 text-xs"
            />
            {captureError && <p className="text-xs text-rose-400">{captureError}</p>}
          </form>
        </div>
      </section>

      {/* Metrics Row */}
      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="monolith-card p-5">
          <div className="flex items-center justify-between text-[var(--text-muted)]">
            <span className="text-xs font-medium uppercase tracking-wider">Saved Resources</span>
            <Archive className="h-4 w-4 text-gold" />
          </div>
          <p className="mt-3 font-heading text-3xl font-bold">{data?.total_resources ?? 0}</p>
        </div>
        <div className="monolith-card p-5">
          <div className="flex items-center justify-between text-[var(--text-muted)]">
            <span className="text-xs font-medium uppercase tracking-wider">Unfinished</span>
            <Clock className="h-4 w-4 text-amber-400" />
          </div>
          <p className="mt-3 font-heading text-3xl font-bold">{data?.unfinished_count ?? 0}</p>
        </div>
        <div className="monolith-card p-5">
          <div className="flex items-center justify-between text-[var(--text-muted)]">
            <span className="text-xs font-medium uppercase tracking-wider">Collections</span>
            <FolderKanban className="h-4 w-4 text-gold" />
          </div>
          <p className="mt-3 font-heading text-3xl font-bold">{data?.collections_count ?? 0}</p>
        </div>
        <div className="monolith-card p-5">
          <div className="flex items-center justify-between text-[var(--text-muted)]">
            <span className="text-xs font-medium uppercase tracking-wider">AI Enriched</span>
            <Layers className="h-4 w-4 text-emerald-400" />
          </div>
          <p className="mt-3 font-heading text-3xl font-bold">{data?.ready_count ?? 0}</p>
        </div>
      </section>

      {/* Recently Saved */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="font-heading text-xl font-semibold">Recently Saved</h2>
          <Link to="/vault" className="inline-flex items-center gap-1 text-sm text-gold hover:underline">
            View Vault <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {!data?.recently_saved.length ? (
          <EmptyState
            title="Your Memora vault is empty"
            description="Save your first GitHub repository, YouTube video, or article above to start building your personal internet memory."
            actionLabel="Add First Resource"
            onAction={() => window.dispatchEvent(new CustomEvent('memora:open-capture'))}
          />
        ) : (
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            {data.recently_saved.map((item) => (
              <ResourceCard key={item.id} item={item} onToggleFinished={handleToggleFinished} />
            ))}
          </div>
        )}
      </section>

      {/* Lower Grid: Platforms, Unfinished, Collections, Activity */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Resources by Platform + Recent Collections */}
        <div className="space-y-6">
          <div className="monolith-card p-5">
            <h3 className="font-heading text-base font-semibold">Resources by Platform</h3>
            <div className="mt-4 space-y-2.5">
              {Object.keys(data?.platform_breakdown || {}).length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No platforms recorded yet.</p>
              ) : (
                Object.entries(data?.platform_breakdown || {}).map(([plat, count]) => (
                  <div key={plat} className="flex items-center justify-between">
                    <PlatformBadge platform={plat} />
                    <span className="font-mono text-sm font-medium">{count}</span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="monolith-card p-5">
            <div className="flex items-center justify-between">
              <h3 className="font-heading text-base font-semibold">Recent Collections</h3>
              <Link to="/collections" className="text-xs text-gold hover:underline">
                Manage
              </Link>
            </div>
            <div className="mt-4 space-y-2.5">
              {!data?.recent_collections.length ? (
                <p className="text-xs text-[var(--text-muted)]">No collections yet.</p>
              ) : (
                data.recent_collections.map((col) => (
                  <Link
                    key={col.id}
                    to="/collections"
                    className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] px-3.5 py-2.5 text-sm transition hover:border-gold/40"
                  >
                    <div className="flex items-center gap-2.5">
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: col.color }}
                      />
                      <span className="font-medium">{col.name}</span>
                    </div>
                    <span className="font-mono text-xs text-[var(--text-muted)]">
                      {col.item_count}
                    </span>
                  </Link>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Unfinished Items */}
        <div className="monolith-card p-5">
          <div className="flex items-center justify-between">
            <h3 className="font-heading text-base font-semibold">Unfinished Items</h3>
            <Link to="/vault?unfinished=true" className="text-xs text-gold hover:underline">
              See all
            </Link>
          </div>
          <div className="mt-4 space-y-3">
            {!data?.unfinished_items.length ? (
              <p className="text-xs text-[var(--text-muted)]">Everything caught up.</p>
            ) : (
              data.unfinished_items.map((item) => (
                <Link
                  key={item.id}
                  to={`/resources/${item.id}`}
                  className="block rounded-xl border border-[var(--border-subtle)] p-3 transition hover:border-gold/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-sm font-medium">{item.title}</span>
                    <PlatformBadge platform={item.platform} />
                  </div>
                  {item.user_note && (
                    <p className="mt-1 truncate text-xs text-[var(--text-muted)]">{item.user_note}</p>
                  )}
                </Link>
              ))
            )}
          </div>
        </div>

        {/* Recent Activity */}
        <div className="monolith-card p-5">
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-gold" />
            <h3 className="font-heading text-base font-semibold">Recent Activity</h3>
          </div>
          <div className="mt-4 space-y-3">
            {!data?.recent_activity.length ? (
              <p className="text-xs text-[var(--text-muted)]">No background processing activity yet.</p>
            ) : (
              data.recent_activity.map((act) => (
                <Link
                  key={act.id}
                  to={`/resources/${act.item_id}`}
                  className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] px-3 py-2 text-xs transition hover:border-gold/40"
                >
                  <span className="truncate font-medium">{act.title}</span>
                  <span className="shrink-0 font-mono text-[11px] text-gold">{act.status}</span>
                </Link>
              ))
            )}
          </div>
        </div>
      </section>
    </div>
  );
};
