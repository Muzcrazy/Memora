import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Circle,
  Cpu,
  ExternalLink,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  StickyNote,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import type { SavedItemDetail } from '../types';
import { PlatformBadge } from '../components/PlatformBadge';
import { StatusBadge } from '../components/StatusBadge';

export const ResourceDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [item, setItem] = useState<SavedItemDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [noteDraft, setNoteDraft] = useState('');
  const [savingNote, setSavingNote] = useState(false);
  const [newAction, setNewAction] = useState('');
  const [reprocessing, setReprocessing] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);

  const load = useCallback(async () => {
    if (!id) return;
    try {
      const data = await api.getResource(id);
      setItem(data);
      setNoteDraft(data.user_note || '');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!item) return;
    if (item.processing_status === 'pending' || item.processing_status === 'processing') {
      const timer = setInterval(load, 2500);
      return () => clearInterval(timer);
    }
  }, [item, load]);

  if (loading) return <div className="monolith-card h-64 animate-pulse" />;
  if (!item) {
    return (
      <div className="monolith-card p-8 text-center">
        <p className="font-heading text-lg">Resource not found.</p>
        <Link to="/vault" className="mt-4 inline-block text-sm text-gold hover:underline">
          Back to Vault
        </Link>
      </div>
    );
  }

  const handleSaveNote = async () => {
    setSavingNote(true);
    try {
      const updated = await api.updateResource(item.id, { user_note: noteDraft });
      setItem(updated);
    } finally {
      setSavingNote(false);
    }
  };

  const handleToggleFinished = async () => {
    const updated = await api.updateResource(item.id, { is_finished: !item.is_finished });
    setItem(updated);
  };

  const handleReprocess = async () => {
    setReprocessing(true);
    try {
      const updated = await api.reprocessResource(item.id);
      setItem(updated);
    } finally {
      setReprocessing(false);
    }
  };

  const handleDelete = async () => {
    await api.deleteResource(item.id);
    navigate('/vault');
  };

  const handleAddAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newAction.trim()) return;
    await api.createActionItem(item.id, newAction.trim());
    setNewAction('');
    load();
  };

  const handleToggleAction = async (actionId: string, current: boolean) => {
    await api.updateActionItem(item.id, actionId, { is_completed: !current });
    load();
  };

  const handleDeleteAction = async (actionId: string) => {
    await api.deleteActionItem(item.id, actionId);
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/vault" className="inline-flex items-center gap-1.5 text-sm text-[var(--text-muted)] hover:text-gold">
          <ArrowLeft className="h-4 w-4" /> Back to Vault
        </Link>
        <div className="flex items-center gap-2.5">
          <button onClick={handleToggleFinished} className="monolith-btn-ghost inline-flex items-center gap-1.5 px-3.5 py-2 text-xs">
            {item.is_finished ? <CheckCircle2 className="h-4 w-4 text-emerald-400" /> : <Circle className="h-4 w-4" />}
            {item.is_finished ? 'Finished' : 'Mark Finished'}
          </button>
          <button onClick={handleReprocess} disabled={reprocessing} className="monolith-btn-ghost inline-flex items-center gap-1.5 px-3.5 py-2 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${reprocessing ? 'animate-spin' : ''}`} />
            Reprocess AI
          </button>
          <button onClick={handleDelete} className="inline-flex items-center gap-1.5 rounded-btn border border-rose-500/30 px-3.5 py-2 text-xs text-rose-400 hover:bg-rose-500/10">
            <Trash2 className="h-3.5 w-3.5" /> Delete
          </button>
        </div>
      </div>

      {/* Header Card */}
      <div className="monolith-card overflow-hidden p-6 md:p-7">
        <div className="flex flex-col gap-6 md:flex-row">
          {item.thumbnail_url && !imgFailed && (
            <img
              src={item.thumbnail_url}
              alt={item.title}
              className="h-40 w-full rounded-xl border border-[var(--border-subtle)] object-cover md:w-64 shrink-0"
              onError={() => setImgFailed(true)}
            />
          )}
          <div className="min-w-0 flex-1 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <PlatformBadge platform={item.platform} />
              <StatusBadge status={item.processing_status} />
              <span className="rounded-full border border-[var(--border-subtle)] px-2.5 py-0.5 font-mono text-xs text-[var(--text-muted)]">
                {item.category}
              </span>
            </div>
            <h1 className="font-heading text-2xl font-bold md:text-3xl">{item.title}</h1>
            {item.resource_type === 'file' && item.file_asset ? (
              <div className="flex flex-wrap items-center gap-3 pt-1">
                <a
                  href={`/api/files/${item.id}/download`}
                  target="_blank"
                  rel="noreferrer"
                  className="monolith-btn-primary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs"
                >
                  Open Original ({item.file_asset.file_extension})
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
                <span className="font-mono text-xs text-[var(--text-muted)]">
                  {(item.file_asset.file_size / 1024).toFixed(1)} KB
                  {item.file_asset.page_count ? ` · ${item.file_asset.page_count} pages` : ''}
                  {item.file_asset.ocr_applied ? ' · OCR applied' : ''}
                </span>
              </div>
            ) : (
              <a
                href={item.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex max-w-full items-center gap-1.5 truncate font-mono text-xs text-gold hover:underline"
              >
                {item.url}
                <ExternalLink className="h-3.5 w-3.5 shrink-0" />
              </a>
            )}
            {item.tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {item.tags.map((t) => (
                  <span key={t.id} className="rounded-md border border-[var(--border-subtle)] px-2 py-0.5 font-mono text-xs text-[var(--text-muted)]">
                    #{t.name}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {item.duplicate_items.length > 0 && (
        <div className="flex items-center gap-2 rounded-2xl border border-amber-400/30 bg-amber-400/10 px-4 py-3 text-xs text-amber-300">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            Duplicate URL detected: you have {item.duplicate_items.length} other saved entry for this URL.
          </span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Original User Note (strictly separated from AI insights) */}
        <div className="monolith-card p-6 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <StickyNote className="h-4 w-4 text-gold" />
              <h2 className="font-heading text-lg font-semibold">Your Personal Note</h2>
            </div>
            <span className="font-mono text-[11px] text-[var(--text-muted)]">Human-authored</span>
          </div>
          <textarea
            rows={5}
            value={noteDraft}
            onChange={(e) => setNoteDraft(e.target.value)}
            placeholder="Write why you saved this resource..."
            className="monolith-input w-full px-4 py-3 text-sm"
          />
          <div className="flex justify-end">
            <button
              onClick={handleSaveNote}
              disabled={savingNote}
              className="monolith-btn-primary inline-flex items-center gap-1.5 px-4 py-2 text-xs"
            >
              <Save className="h-3.5 w-3.5" />
              {savingNote ? 'Saving...' : 'Save Note'}
            </button>
          </div>
        </div>

        {/* AI Insights (strictly separated from user note) */}
        <div className="monolith-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-gold" />
              <h2 className="font-heading text-lg font-semibold">AI Insights</h2>
            </div>
            {item.ai_insights?.model_used && (
              <span className="font-mono text-[11px] text-[var(--text-muted)]">
                {item.ai_insights.model_used}
              </span>
            )}
          </div>

          {!item.ai_insights || item.ai_insights.status === 'unavailable' ? (
            <div className="rounded-xl border border-[var(--border-subtle)] bg-gold/5 p-4 text-xs text-[var(--text-muted)]">
              {item.ai_insights?.error_message ||
                'AI insights are pending or Ollama is currently offline. Your URL and personal note are safely stored.'}
            </div>
          ) : (
            <div className="space-y-3 text-sm">
              {item.ai_insights.summary && (
                <div>
                  <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">Summary</p>
                  <p className="mt-1 leading-relaxed">{item.ai_insights.summary}</p>
                </div>
              )}
              {item.ai_insights.inferred_intention && (
                <div>
                  <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">Inferred Intention</p>
                  <p className="mt-1 text-gold">{item.ai_insights.inferred_intention}</p>
                </div>
              )}
              {item.ai_insights.technologies.length > 0 && (
                <div>
                  <p className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">Technologies</p>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {item.ai_insights.technologies.map((tech) => (
                      <span key={tech} className="inline-flex items-center gap-1 rounded-lg border border-gold/25 bg-gold/10 px-2.5 py-0.5 font-mono text-xs text-gold">
                        <Cpu className="h-3 w-3" /> {tech}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* File Preview & Extracted Text (for File Vault items) */}
      {item.resource_type === 'file' && item.file_asset && (
        <div className="monolith-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-heading text-lg font-semibold">File Preview &amp; Extracted Content</h2>
            <span className="font-mono text-[11px] text-[var(--text-muted)]">
              SHA-256: {item.file_asset.sha256_hash.slice(0, 16)}…
            </span>
          </div>

          {item.platform === 'image' && (
            <img
              src={`/api/files/${item.id}/download?inline=true`}
              alt={item.file_asset.original_filename}
              className="max-h-96 rounded-xl border border-[var(--border-subtle)] object-contain bg-black/30"
            />
          )}

          {item.file_asset.file_extension === '.pdf' && (
            <iframe
              src={`/api/files/${item.id}/download?inline=true`}
              title={item.file_asset.original_filename}
              className="h-96 w-full rounded-xl border border-[var(--border-subtle)] bg-black/20"
            />
          )}

          {item.extracted_content?.main_text && (
            <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-4 font-mono text-xs leading-relaxed">
              {item.extracted_content.main_text}
            </pre>
          )}
        </div>
      )}

      {/* Action Checklist & Related Resources */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="monolith-card p-6 space-y-4">
          <h2 className="font-heading text-lg font-semibold">Action Checklist</h2>
          <form onSubmit={handleAddAction} className="flex gap-2">
            <input
              type="text"
              value={newAction}
              onChange={(e) => setNewAction(e.target.value)}
              placeholder="Add a next step (e.g., Clone repo, Read docs)..."
              className="monolith-input flex-1 px-3.5 py-2 text-sm"
            />
            <button type="submit" className="monolith-btn-primary px-3.5 py-2 text-sm">
              <Plus className="h-4 w-4" />
            </button>
          </form>
          <div className="space-y-2">
            {item.action_items.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">No action items yet.</p>
            ) : (
              item.action_items.map((act) => (
                <div key={act.id} className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] px-3.5 py-2.5">
                  <button
                    onClick={() => handleToggleAction(act.id, act.is_completed)}
                    className="flex flex-1 items-center gap-2.5 text-left text-sm"
                  >
                    {act.is_completed ? (
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                    ) : (
                      <Circle className="h-4 w-4 shrink-0 text-[var(--text-muted)]" />
                    )}
                    <span className={act.is_completed ? 'line-through text-[var(--text-muted)]' : ''}>
                      {act.title}
                    </span>
                  </button>
                  <button
                    onClick={() => handleDeleteAction(act.id)}
                    className="text-[var(--text-muted)] hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="monolith-card p-6 space-y-4">
          <h2 className="font-heading text-lg font-semibold">Related Resources</h2>
          {item.related_items.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)]">
              No related resources detected yet. Save more links with shared tags or topics.
            </p>
          ) : (
            <div className="space-y-2.5">
              {item.related_items.map((rel) => (
                <Link
                  key={rel.id}
                  to={`/resources/${rel.id}`}
                  className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] px-3.5 py-2.5 transition hover:border-gold/40"
                >
                  <span className="truncate text-sm font-medium">{rel.title}</span>
                  <PlatformBadge platform={rel.platform} />
                </Link>
              ))}
            </div>
          )}

          {item.extracted_content?.error_message && (
            <div className="rounded-xl border border-amber-400/25 bg-amber-400/5 p-3 text-xs text-amber-300">
              Extraction note: {item.extracted_content.error_message}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
