import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  FileText,
  FolderOpen,
  Loader2,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type { CollectionItem } from '../types';

interface Props {
  open: boolean;
  onClose: () => void;
  onImported: (itemId: string) => void;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export const AddFilesModal: React.FC<Props> = ({ open, onClose, onImported }) => {
  const [mode, setMode] = useState<'upload' | 'path' | 'shared'>('upload');
  const [files, setFiles] = useState<File[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [note, setNote] = useState('');
  const [tagsRaw, setTagsRaw] = useState('');
  const [collectionId, setCollectionId] = useState('');
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Local path mode (macOS desktop / localhost)
  const [localPath, setLocalPath] = useState('');
  const [inspected, setInspected] = useState<{
    resolved_path: string;
    filename: string;
    extension: string;
    file_size: number;
    platform: string;
    duplicate: boolean;
  } | null>(null);
  const [inspecting, setInspecting] = useState(false);

  // Shared macOS folder (/Users/Shared/MemoraImports)
  const [sharedInfo, setSharedInfo] = useState<{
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
  } | null>(null);
  const [selectedShared, setSelectedShared] = useState<string[]>([]);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!open) return;
    api.listCollections().then(setCollections).catch(() => {});
    if (window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost') {
      api.getSharedDirectory().then(setSharedInfo).catch(() => {});
    }
  }, [open]);

  if (!open) return null;

  const isLocalhost =
    window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost';

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setDragActive(false);
    const dropped = Array.from(e.dataTransfer.files || []);
    if (dropped.length > 0) {
      setFiles((prev) => [...prev, ...dropped]);
    }
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (files.length === 0) {
      setError('Select or drop at least one file.');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const fd = new FormData();
      files.forEach((f) => fd.append('files', f));
      fd.append('note', note.trim());
      fd.append('tags', tagsRaw.trim());
      if (collectionId) fd.append('collection_id', collectionId);
      fd.append('allow_duplicate', 'true');

      const res = await api.uploadFiles(fd);
      const firstId = res.results[0]?.item?.id;
      setFiles([]);
      setNote('');
      setTagsRaw('');
      setCollectionId('');
      onClose();
      if (firstId) onImported(firstId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'File upload failed');
    } finally {
      setSubmitting(false);
    }
  };

  const handleInspectPath = async () => {
    if (!localPath.trim()) return;
    setInspecting(true);
    setError(null);
    setInspected(null);
    try {
      const info = await api.inspectLocalPath(localPath.trim());
      setInspected(info);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not inspect path');
    } finally {
      setInspecting(false);
    }
  };

  const handleImportPath = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inspected) return;
    setSubmitting(true);
    setError(null);
    try {
      const tags = tagsRaw
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const item = await api.importLocalPath({
        path: inspected.resolved_path,
        note: note.trim(),
        tags,
        collection_id: collectionId || null,
        allow_duplicate: true,
      });
      setLocalPath('');
      setInspected(null);
      setNote('');
      setTagsRaw('');
      setCollectionId('');
      onClose();
      onImported(item.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to import local file');
    } finally {
      setSubmitting(false);
    }
  };

  const handleImportShared = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedShared.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const tags = tagsRaw
        .split(',')
        .map((t) => t.trim())
        .filter(Boolean);
      const res = await api.importSharedFiles({
        filenames: selectedShared,
        note: note.trim(),
        tags,
        collection_id: collectionId || null,
        allow_duplicate: true,
      });
      const firstId = res.results[0]?.item?.id;
      setSelectedShared([]);
      setNote('');
      setTagsRaw('');
      setCollectionId('');
      onClose();
      if (firstId) onImported(firstId);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Shared import failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-md">
      <div className="monolith-card w-full max-w-xl p-6 md:p-7 max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-gold/30 bg-gold/10 text-gold">
              <FileText className="h-4 w-4" />
            </div>
            <div>
              <h2 className="font-heading text-xl font-semibold">Add Files</h2>
              <p className="text-xs text-[var(--text-muted)]">
                PDF, images (OCR), DOCX, CSV/XLSX, Markdown, or code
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

        {isLocalhost && (
          <div className="mt-4 flex gap-2 rounded-xl border border-[var(--border-subtle)] p-1">
            <button
              type="button"
              onClick={() => {
                setMode('upload');
                setError(null);
              }}
              className={`flex-1 rounded-lg py-1.5 text-xs font-medium transition ${
                mode === 'upload' ? 'bg-gold/15 text-gold' : 'text-[var(--text-muted)]'
              }`}
            >
              Upload / Drag &amp; Drop
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('path');
                setError(null);
              }}
              className={`flex-1 rounded-lg py-1.5 text-xs font-medium transition ${
                mode === 'path' ? 'bg-gold/15 text-gold' : 'text-[var(--text-muted)]'
              }`}
            >
              Mac File Path (~/)
            </button>
            <button
              type="button"
              onClick={() => {
                setMode('shared');
                setError(null);
                api.getSharedDirectory().then(setSharedInfo).catch(() => {});
              }}
              className={`flex-1 rounded-lg py-1.5 text-xs font-medium transition ${
                mode === 'shared' ? 'bg-gold/15 text-gold' : 'text-[var(--text-muted)]'
              }`}
            >
              Shared Folder
            </button>
          </div>
        )}

        {mode === 'shared' ? (
          <form onSubmit={handleImportShared} className="mt-4 space-y-4">
            {!sharedInfo?.exists || !sharedInfo.readable ? (
              <div className="rounded-xl border border-amber-400/30 bg-amber-400/10 p-4 text-xs space-y-2">
                <p className="font-semibold text-amber-300">
                  Shared folder not configured: {sharedInfo?.path || '/Users/Shared/MemoraImports'}
                </p>
                <p className="text-[var(--text-muted)]">
                  Run these commands once on macOS so both accounts (e.g., muzamil &amp; work2) can share files safely:
                </p>
                <pre className="rounded-lg bg-black/50 p-2.5 font-mono text-[11px] text-ivory overflow-x-auto">
{`sudo mkdir -p /Users/Shared/MemoraImports
sudo chmod 1777 /Users/Shared/MemoraImports`}
                </pre>
              </div>
            ) : sharedInfo.files.length === 0 ? (
              <div className="rounded-xl border border-[var(--border-subtle)] p-4 text-xs text-[var(--text-muted)]">
                Shared folder <code className="text-gold">{sharedInfo.path}</code> is ready, but contains no supported files yet.
              </div>
            ) : (
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {sharedInfo.files.map((sf) => {
                  const checked = selectedShared.includes(sf.filename);
                  return (
                    <label
                      key={sf.filename}
                      className="flex cursor-pointer items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] px-3 py-2 text-xs hover:border-gold/40"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) => {
                            setSelectedShared((prev) =>
                              e.target.checked
                                ? [...prev, sf.filename]
                                : prev.filter((n) => n !== sf.filename)
                            );
                          }}
                          className="accent-[#D8A84F]"
                        />
                        <span className="truncate font-medium">{sf.filename}</span>
                      </div>
                      <div className="flex items-center gap-2 shrink-0 text-[var(--text-muted)]">
                        {sf.duplicate && <span className="text-amber-300">Dup</span>}
                        <span className="font-mono">{formatBytes(sf.file_size)}</span>
                      </div>
                    </label>
                  );
                })}
              </div>
            )}

            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Personal note (optional)..."
              className="monolith-input w-full px-3.5 py-2 text-sm"
            />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input
                type="text"
                value={tagsRaw}
                onChange={(e) => setTagsRaw(e.target.value)}
                placeholder="Tags (comma separated)"
                className="monolith-input px-3.5 py-2 text-sm"
              />
              <select
                value={collectionId}
                onChange={(e) => setCollectionId(e.target.value)}
                className="monolith-input px-3.5 py-2 text-sm"
              >
                <option value="">Collection (optional)</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            {error && (
              <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300">
                {error}
              </div>
            )}

            <div className="flex justify-end gap-3 pt-1">
              <button type="button" onClick={onClose} className="monolith-btn-ghost px-4 py-2 text-sm">
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || selectedShared.length === 0}
                className="monolith-btn-primary inline-flex items-center gap-2 px-5 py-2 text-sm disabled:opacity-50"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Import Selected ({selectedShared.length})
              </button>
            </div>
          </form>
        ) : mode === 'upload' ? (
          <form onSubmit={handleUploadSubmit} className="mt-4 space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`cursor-pointer rounded-2xl border-2 border-dashed p-6 text-center transition ${
                dragActive
                  ? 'border-gold bg-gold/10'
                  : 'border-[var(--border-subtle)] hover:border-gold/50'
              }`}
            >
              <Upload className="mx-auto h-7 w-7 text-gold" />
              <p className="mt-2 text-sm font-medium">
                Drop files here or click to browse
              </p>
              <p className="mt-1 text-xs text-[var(--text-muted)]">
                Up to 50 MB per file · PDF, PNG/JPG/WEBP/GIF, DOCX, CSV/XLSX, MD, TXT, Code
              </p>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                onChange={(e) => {
                  const picked = Array.from(e.target.files || []);
                  if (picked.length > 0) setFiles((prev) => [...prev, ...picked]);
                  e.target.value = '';
                }}
                className="hidden"
              />
            </div>

            {files.length > 0 && (
              <div className="space-y-2 max-h-36 overflow-y-auto">
                {files.map((f, idx) => (
                  <div
                    key={`${f.name}-${idx}`}
                    className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] px-3 py-2 text-xs"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium">{f.name}</p>
                      <p className="font-mono text-[11px] text-[var(--text-muted)]">
                        {formatBytes(f.size)} · {f.type || 'file'}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setFiles((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-[var(--text-muted)] hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Personal Note
              </label>
              <textarea
                rows={2}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="Why are you saving these files?"
                className="monolith-input w-full px-3.5 py-2 text-sm"
              />
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input
                type="text"
                value={tagsRaw}
                onChange={(e) => setTagsRaw(e.target.value)}
                placeholder="Tags (comma separated)"
                className="monolith-input px-3.5 py-2 text-sm"
              />
              <select
                value={collectionId}
                onChange={(e) => setCollectionId(e.target.value)}
                className="monolith-input px-3.5 py-2 text-sm"
              >
                <option value="">Collection (optional)</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            {error && (
              <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300">
                {error}
              </div>
            )}

            <div className="flex justify-end gap-3 pt-1">
              <button type="button" onClick={onClose} className="monolith-btn-ghost px-4 py-2 text-sm">
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || files.length === 0}
                className="monolith-btn-primary inline-flex items-center gap-2 px-5 py-2 text-sm disabled:opacity-50"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Import {files.length > 0 ? `(${files.length})` : ''}
              </button>
            </div>
          </form>
        ) : (
          <form onSubmit={handleImportPath} className="mt-4 space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium uppercase tracking-wider text-[var(--text-muted)]">
                Local File Path
              </label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={localPath}
                  onChange={(e) => {
                    setLocalPath(e.target.value);
                    setInspected(null);
                  }}
                  placeholder="~/Documents/architecture.pdf"
                  className="monolith-input flex-1 px-3.5 py-2 text-sm font-mono"
                />
                <button
                  type="button"
                  onClick={handleInspectPath}
                  disabled={inspecting || !localPath.trim()}
                  className="monolith-btn-ghost inline-flex items-center gap-1.5 px-3.5 py-2 text-xs"
                >
                  {inspecting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FolderOpen className="h-3.5 w-3.5" />}
                  Inspect
                </button>
              </div>
            </div>

            {inspected && (
              <div className="rounded-xl border border-gold/30 bg-gold/5 p-3.5 text-xs space-y-1">
                <p className="font-heading font-semibold text-sm">{inspected.filename}</p>
                <p className="font-mono text-[11px] text-[var(--text-muted)] break-all">
                  {inspected.resolved_path}
                </p>
                <p className="text-[var(--text-muted)]">
                  Size: {formatBytes(inspected.file_size)} · Type: {inspected.platform} ({inspected.extension})
                </p>
                {inspected.duplicate && (
                  <p className="flex items-center gap-1.5 text-amber-300 pt-1">
                    <AlertTriangle className="h-3.5 w-3.5" /> Duplicate SHA-256 detected in vault.
                  </p>
                )}
              </div>
            )}

            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Personal note (optional)..."
              className="monolith-input w-full px-3.5 py-2 text-sm"
            />

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <input
                type="text"
                value={tagsRaw}
                onChange={(e) => setTagsRaw(e.target.value)}
                placeholder="Tags (comma separated)"
                className="monolith-input px-3.5 py-2 text-sm"
              />
              <select
                value={collectionId}
                onChange={(e) => setCollectionId(e.target.value)}
                className="monolith-input px-3.5 py-2 text-sm"
              >
                <option value="">Collection (optional)</option>
                {collections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            {error && (
              <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300">
                {error}
              </div>
            )}

            <div className="flex justify-end gap-3 pt-1">
              <button type="button" onClick={onClose} className="monolith-btn-ghost px-4 py-2 text-sm">
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting || !inspected}
                className="monolith-btn-primary inline-flex items-center gap-2 px-5 py-2 text-sm disabled:opacity-50"
              >
                {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
                Confirm Import
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
