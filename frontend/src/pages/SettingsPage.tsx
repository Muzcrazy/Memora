import React, { useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  Copy,
  Cpu,
  Database,
  Download,
  Eye,
  EyeOff,
  KeyRound,
  RefreshCw,
  Server,
  Smartphone,
  Upload,
  XCircle,
} from 'lucide-react';
import { api } from '../api/client';
import type { AppSettings } from '../types';
import { useTheme } from '../context/ThemeContext';

export const SettingsPage: React.FC = () => {
  const { theme, setTheme } = useTheme();
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [ollamaUrl, setOllamaUrl] = useState('');
  const [ollamaModel, setOllamaModel] = useState('');
  const [embedModel, setEmbedModel] = useState('');
  const [saving, setSaving] = useState(false);
  const [reindexing, setReindexing] = useState(false);
  const [showToken, setShowToken] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const load = async () => {
    const res = await api.getSettings();
    setSettings(res);
    setOllamaUrl(res.ollama_base_url);
    setOllamaModel(res.ollama_model);
    setEmbedModel(res.ollama_embed_model);
  };

  useEffect(() => {
    load();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    try {
      const updated = await api.updateSettings({
        ollama_base_url: ollamaUrl.trim(),
        ollama_model: ollamaModel.trim(),
        ollama_embed_model: embedModel.trim(),
      });
      setSettings(updated);
      setStatusMsg('Settings saved.');
    } finally {
      setSaving(false);
    }
  };

  const handleReindex = async () => {
    setReindexing(true);
    setStatusMsg(null);
    try {
      const res = await api.reindexSemanticIndex();
      if (res.success) {
        setStatusMsg(`Rebuilt semantic index: ${res.indexed_items} resource(s), ${res.total_vectors} vector(s).`);
      } else {
        setStatusMsg(`Reindex failed: ${res.error || 'Unknown error'}`);
      }
      await load();
    } finally {
      setReindexing(false);
    }
  };

  const handleRotateToken = async () => {
    const res = await api.rotateApiToken();
    setSettings((prev) => (prev ? { ...prev, api_token: res.api_token } : prev));
    setStatusMsg('API token rotated. Update Chrome extension / mobile devices with the new token.');
  };

  const handleCopyToken = async () => {
    if (!settings?.api_token) return;
    await navigator.clipboard.writeText(settings.api_token);
    setStatusMsg('API token copied to clipboard.');
  };

  const handleRestoreFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      const res = await api.restoreBackup(parsed);
      setStatusMsg(
        `Restored ${res.restored_items} resource(s) and ${res.restored_collections} collection(s).`
      );
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Failed to restore backup');
    } finally {
      e.target.value = '';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-heading text-3xl font-bold">Settings</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Configure local Ollama models, inspect backend health, and manage backups.
          </p>
        </div>
        <button onClick={load} className="monolith-btn-ghost inline-flex items-center gap-1.5 px-3.5 py-2 text-xs">
          <RefreshCw className="h-3.5 w-3.5" /> Refresh Status
        </button>
      </div>

      {/* Health & Status Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
        <div className="monolith-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Backend Health
            </span>
            <Server className="h-4 w-4 text-gold" />
          </div>
          <div className="mt-3 flex items-center gap-2">
            {settings?.backend_healthy ? (
              <>
                <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                <span className="font-heading font-semibold">Online</span>
              </>
            ) : (
              <>
                <XCircle className="h-5 w-5 text-rose-400" />
                <span className="font-heading font-semibold">Offline</span>
              </>
            )}
          </div>
          <p className="mt-2 font-mono text-xs text-[var(--text-muted)]">
            Version {settings?.app_version || '0.1.0'}
          </p>
        </div>

        <div className="monolith-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Ollama Local AI
            </span>
            <Cpu className="h-4 w-4 text-gold" />
          </div>
          <div className="mt-3 flex items-center gap-2">
            {settings?.ollama_online ? (
              <>
                <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                <span className="font-heading font-semibold">Connected</span>
              </>
            ) : (
              <>
                <XCircle className="h-5 w-5 text-amber-400" />
                <span className="font-heading font-semibold">Offline</span>
              </>
            )}
          </div>
          <p className="mt-2 text-xs text-[var(--text-muted)]">
            {settings?.available_models.length
              ? `${settings.available_models.length} local model(s) detected`
              : 'Capture & search continue working offline'}
          </p>
        </div>

        <div className="monolith-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Local Storage
            </span>
            <Database className="h-4 w-4 text-gold" />
          </div>
          <p className="mt-3 truncate font-mono text-xs text-[var(--text-primary)]" title={settings?.db_path}>
            {settings?.db_path || 'Loading...'}
          </p>
          <p className="mt-1 truncate font-mono text-[11px] text-[var(--text-muted)]">
            {settings?.data_dir}
          </p>
        </div>

        <div className="monolith-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Qdrant Semantic Index
            </span>
            <Database className="h-4 w-4 text-gold" />
          </div>
          <div className="mt-3 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              {settings?.qdrant_online ? (
                <>
                  <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                  <span className="font-heading font-semibold">Ready</span>
                </>
              ) : (
                <>
                  <XCircle className="h-5 w-5 text-amber-400" />
                  <span className="font-heading font-semibold">Unavailable</span>
                </>
              )}
            </div>
            <span className="font-mono text-xs text-gold">
              {settings?.qdrant_vector_count ?? 0} vecs
            </span>
          </div>
          <button
            type="button"
            onClick={handleReindex}
            disabled={reindexing}
            className="monolith-btn-ghost mt-3 inline-flex w-full items-center justify-center gap-1.5 py-1.5 text-xs disabled:opacity-50"
          >
            <RefreshCw className={`h-3 w-3 ${reindexing ? 'animate-spin' : ''}`} />
            {reindexing ? 'Rebuilding...' : 'Rebuild Semantic Index'}
          </button>
        </div>
      </div>

      {/* Ollama Configuration */}
      <form onSubmit={handleSave} className="monolith-card p-6 space-y-4">
        <h2 className="font-heading text-lg font-semibold">AI Model Configuration</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Ollama Endpoint
            </label>
            <input
              type="url"
              value={ollamaUrl}
              onChange={(e) => setOllamaUrl(e.target.value)}
              className="monolith-input w-full px-3.5 py-2.5 text-sm font-mono"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Instruct Model (Qwen)
            </label>
            {settings?.available_models.length ? (
              <select
                value={ollamaModel}
                onChange={(e) => setOllamaModel(e.target.value)}
                className="monolith-input w-full px-3.5 py-2.5 text-sm font-mono"
              >
                {!settings.available_models.includes(ollamaModel) && (
                  <option value={ollamaModel}>{ollamaModel} (not pulled)</option>
                )}
                {settings.available_models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            ) : (
              <input
                type="text"
                value={ollamaModel}
                onChange={(e) => setOllamaModel(e.target.value)}
                className="monolith-input w-full px-3.5 py-2.5 text-sm font-mono"
              />
            )}
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Embedding Model
            </label>
            <input
              type="text"
              value={embedModel}
              onChange={(e) => setEmbedModel(e.target.value)}
              className="monolith-input w-full px-3.5 py-2.5 text-sm font-mono"
            />
          </div>
        </div>
        <div className="flex items-center justify-between pt-2">
          {statusMsg ? (
            <span className="text-xs text-gold">{statusMsg}</span>
          ) : (
            <span className="text-xs text-[var(--text-muted)]">
              Saved locally to settings.json
            </span>
          )}
          <button type="submit" disabled={saving} className="monolith-btn-primary px-5 py-2.5 text-sm">
            {saving ? 'Saving...' : 'Save Configuration'}
          </button>
        </div>
      </form>

      {/* Chrome Extension & Mobile LAN Access */}
      <div className="monolith-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-gold" />
            <h2 className="font-heading text-lg font-semibold">
              Chrome Extension &amp; Mobile Capture Auth
            </h2>
          </div>
          <span className="font-mono text-xs text-[var(--text-muted)]">
            Header: X-Memora-Token
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="space-y-2">
            <label className="block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              Local API Token
            </label>
            <div className="flex items-center gap-2">
              <input
                type={showToken ? 'text' : 'password'}
                readOnly
                value={settings?.api_token || ''}
                className="monolith-input flex-1 px-3.5 py-2 text-xs font-mono"
              />
              <button
                type="button"
                onClick={() => setShowToken((v) => !v)}
                className="monolith-btn-ghost p-2"
                title={showToken ? 'Hide token' : 'Show token'}
              >
                {showToken ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
              <button
                type="button"
                onClick={handleCopyToken}
                className="monolith-btn-ghost p-2"
                title="Copy token"
              >
                <Copy className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={handleRotateToken}
                className="monolith-btn-ghost px-3 py-2 text-xs"
              >
                Rotate
              </button>
            </div>
          </div>

          <div className="space-y-2">
            <label className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
              <Smartphone className="h-3.5 w-3.5 text-gold" />
              Mobile / LAN Access
            </label>
            <p className="font-mono text-xs text-gold">
              {settings?.lan_ip ? `http://${settings.lan_ip}:8742/share` : 'http://127.0.0.1:8742/share'}
            </p>
            <p className="text-xs text-[var(--text-muted)]">
              For mobile devices on the same Wi-Fi, start Memora with{' '}
              <code className="text-gold">MEMORA_HOST=0.0.0.0</code> and enter this API token on{' '}
              <code className="text-gold">/share</code>. Mobile capture requires your Mac to be awake on the same local network.
            </p>
          </div>
        </div>
      </div>

      {/* Theme & Backup */}
      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="monolith-card p-6 space-y-4">
          <h2 className="font-heading text-lg font-semibold">Appearance</h2>
          <p className="text-xs text-[var(--text-muted)]">
            Choose between Obsidian Dark and Warm Alabaster Light themes.
          </p>
          <div className="flex gap-3">
            <button
              type="button"
              onClick={() => setTheme('dark')}
              className={`flex-1 rounded-xl border px-4 py-3 text-sm font-medium transition ${
                theme === 'dark'
                  ? 'border-gold bg-gold/15 text-gold'
                  : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
              }`}
            >
              Obsidian Dark
            </button>
            <button
              type="button"
              onClick={() => setTheme('light')}
              className={`flex-1 rounded-xl border px-4 py-3 text-sm font-medium transition ${
                theme === 'light'
                  ? 'border-gold bg-gold/15 text-gold'
                  : 'border-[var(--border-subtle)] text-[var(--text-muted)]'
              }`}
            >
              Alabaster Light
            </button>
          </div>
        </div>

        <div className="monolith-card p-6 space-y-4">
          <h2 className="font-heading text-lg font-semibold">Backup & Restore</h2>
          <p className="text-xs text-[var(--text-muted)]">
            Export your entire Memora vault as JSON or restore from a previous backup.
          </p>
          <div className="flex flex-wrap gap-3">
            <a
              href="/api/settings/backup"
              download="memora-backup.json"
              className="monolith-btn-primary inline-flex items-center gap-2 px-4 py-2.5 text-sm"
            >
              <Download className="h-4 w-4" /> Export Backup
            </a>
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="monolith-btn-ghost inline-flex items-center gap-2 px-4 py-2.5 text-sm"
            >
              <Upload className="h-4 w-4" /> Restore Backup
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/json"
              onChange={handleRestoreFile}
              className="hidden"
            />
          </div>
        </div>
      </div>
    </div>
  );
};
