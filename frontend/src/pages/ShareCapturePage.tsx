import React, { useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, KeyRound, Loader2, Share2 } from 'lucide-react';
import { api } from '../api/client';

export const ShareCapturePage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const initialUrl = useMemo(() => {
    const direct = searchParams.get('url') || '';
    if (direct.startsWith('http')) return direct;
    const text = searchParams.get('text') || '';
    const match = text.match(/https?:\/\/[^\s]+/i);
    return match ? match[0] : '';
  }, [searchParams]);

  const initialNote = useMemo(() => {
    const title = searchParams.get('title') || '';
    const text = searchParams.get('text') || '';
    const cleaned = text.replace(/https?:\/\/[^\s]+/gi, '').trim();
    return [title, cleaned].filter(Boolean).join(' — ');
  }, [searchParams]);

  const [url, setUrl] = useState(initialUrl);
  const [note, setNote] = useState(initialNote);
  const [tagsRaw, setTagsRaw] = useState('');
  const [token, setToken] = useState(() => localStorage.getItem('memora-api-token') || '');
  const [saving, setSaving] = useState(false);
  const [savedId, setSavedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (token.trim()) {
      localStorage.setItem('memora-api-token', token.trim());
    }
    setSaving(true);
    try {
      const tags = tagsRaw
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const res = await api.captureResource({
        url: url.trim(),
        note: note.trim(),
        tags,
        allow_duplicate: true,
      });
      setSavedId(res.item.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save shared link');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-lg space-y-6">
      <div className="monolith-card p-6 space-y-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-gold/30 bg-gold/10 text-gold">
            <Share2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-heading text-2xl font-bold">Mobile Share Capture</h1>
            <p className="text-xs text-[var(--text-muted)]">
              Save shared links directly into your Mac&apos;s Memora vault
            </p>
          </div>
        </div>

        {savedId ? (
          <div className="space-y-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm">
            <div className="flex items-center gap-2 font-medium text-emerald-400">
              <CheckCircle2 className="h-5 w-5" />
              Saved to Memora!
            </div>
            <div className="flex gap-3">
              <button
                onClick={() => navigate(`/resources/${savedId}`)}
                className="monolith-btn-primary px-4 py-2 text-xs"
              >
                View Resource
              </button>
              <button
                onClick={() => navigate('/vault')}
                className="monolith-btn-ghost px-4 py-2 text-xs"
              >
                Go to Vault
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSave} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Shared URL *
              </label>
              <input
                type="url"
                required
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://..."
                className="monolith-input w-full px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Personal Note
              </label>
              <textarea
                rows={3}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Why are you saving this?"
                className="monolith-input w-full px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Tags (comma separated)
              </label>
              <input
                type="text"
                value={tagsRaw}
                onChange={(e) => setTagsRaw(e.target.value)}
                placeholder="mobile, reading-list"
                className="monolith-input w-full px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label className="mb-1.5 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                <KeyRound className="h-3.5 w-3.5 text-gold" />
                API Token (required when accessing over LAN)
              </label>
              <input
                type="password"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Paste token from Memora Settings..."
                className="monolith-input w-full px-3.5 py-2 text-xs font-mono"
              />
            </div>

            {error && <p className="text-xs text-rose-400">{error}</p>}

            <button
              type="submit"
              disabled={saving}
              className="monolith-btn-primary flex w-full items-center justify-center gap-2 py-2.5 text-sm"
            >
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              Save to Memora
            </button>
          </form>
        )}
      </div>
    </div>
  );
};
