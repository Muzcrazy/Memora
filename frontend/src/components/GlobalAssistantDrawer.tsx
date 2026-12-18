import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  AlertCircle,
  FileUp,
  Loader2,
  Maximize2,
  MessageSquarePlus,
  Minimize2,
  RotateCcw,
  Send,
  Sparkles,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import type { ChatMessage, Conversation } from '../types';
import { BulkCapturePreviewCard } from './BulkCapturePreviewCard';
import { MarkdownMessage } from './MarkdownMessage';
import { PlatformBadge } from './PlatformBadge';

const ACTIVE_CONV_KEY = 'memora-active-conv-id';

export const GlobalAssistantDrawer: React.FC = () => {
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [conversation, setConversation] = useState<Conversation | null>(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<{ text: string; message: string } | null>(null);
  const [modeOverride, setModeOverride] = useState<'auto' | 'context' | 'global'>('auto');

  const sendingRef = useRef(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const contextInfo = useMemo(() => {
    const path = location.pathname;
    const resMatch = path.match(/^\/resources\/([^/]+)$/);
    const itemId = resMatch ? resMatch[1] : null;
    const collectionId = path === '/collections' ? sessionStorage.getItem('memora-active-collection-id') : null;
    return {
      route: path,
      itemId,
      collectionId,
      hasEntityContext: Boolean(itemId || collectionId),
    };
  }, [location.pathname, open]);

  const effectiveMode: 'context' | 'global' =
    modeOverride === 'auto'
      ? contextInfo.hasEntityContext
        ? 'context'
        : 'global'
      : modeOverride;

  // Cmd+J (macOS) / Ctrl+J global shortcut
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'j') {
        e.preventDefault();
        setOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const syncConversationFromStore = () => {
    const savedId = localStorage.getItem(ACTIVE_CONV_KEY);
    api
      .listConversations()
      .then((list) => {
        if (savedId) {
          const found = list.find((c) => c.id === savedId);
          if (found) {
            setConversation(found);
            return;
          }
        }
        if (!savedId) {
          setConversation(null);
          return;
        }
        if (list.length > 0) {
          setConversation(list[0]);
          localStorage.setItem(ACTIVE_CONV_KEY, list[0].id);
        }
      })
      .catch(() => {});
  };

  useEffect(() => {
    if (!open) return;
    syncConversationFromStore();
    const onSync = () => syncConversationFromStore();
    window.addEventListener('memora:conversations-updated', onSync);
    return () => window.removeEventListener('memora:conversations-updated', onSync);
  }, [open]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [conversation?.messages?.length, sending, sendError, open]);

  const handleSend = async (promptText?: string, isRetry = false) => {
    const text = (promptText ?? input).trim();
    if (!text || sendingRef.current) return;

    sendingRef.current = true;
    setSending(true);
    setSendError(null);
    if (!promptText && !isRetry) setInput('');

    const targetConvId = conversation?.id || null;

    if (!isRetry) {
      const optimisticMsg: ChatMessage = {
        id: `temp-user-${Date.now()}`,
        role: 'user',
        content: text,
        sources: [],
        created_at: new Date().toISOString(),
      };
      setConversation((prev) =>
        prev
          ? { ...prev, messages: [...prev.messages, optimisticMsg] }
          : {
              id: '',
              title: text.slice(0, 60),
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
              messages: [optimisticMsg],
            }
      );
    }

    try {
      const updated = await api.queryMemoryAI({
        conversation_id: targetConvId || null,
        message: text,
        retrieval_mode: effectiveMode,
        context_route: contextInfo.route,
        context_item_id: contextInfo.itemId,
        context_collection_id: contextInfo.collectionId,
      });
      setConversation(updated);
      localStorage.setItem(ACTIVE_CONV_KEY, updated.id);
      window.dispatchEvent(new CustomEvent('memora:conversations-updated'));
    } catch (err) {
      setSendError({
        text: err instanceof Error ? err.message : 'Failed to reach Memory AI.',
        message: text,
      });
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  };

  const handleConfirmDelete = async (itemId: string) => {
    if (sendingRef.current) return;
    sendingRef.current = true;
    setSending(true);
    try {
      const updated = await api.queryMemoryAI({
        conversation_id: conversation?.id || null,
        message: 'Confirm removal',
        confirm_action: { type: 'delete_item', item_id: itemId },
      });
      setConversation(updated);
      window.dispatchEvent(new CustomEvent('memora:conversations-updated'));
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  };

  return (
    <>
      {!open && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          title="Open Memora AI (⌘J)"
          className="monolith-btn-primary fixed bottom-5 right-5 z-40 inline-flex items-center gap-2 px-4 py-3 text-sm shadow-gold"
        >
          <Sparkles className="h-4 w-4" />
          <span className="hidden sm:inline">Memora AI</span>
          <span className="rounded bg-black/20 px-1.5 py-0.5 font-mono text-[10px]">⌘J</span>
        </button>
      )}

      {open && (
        <div
          className={`fixed z-50 flex flex-col monolith-card shadow-2xl transition-all ${
            expanded
              ? 'inset-4 md:inset-10'
              : 'bottom-4 right-4 h-[min(580px,calc(100vh-2rem))] w-[calc(100vw-2rem)] sm:w-[440px]'
          }`}
        >
          <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-3">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-gold" />
              <span className="font-heading text-sm font-semibold">Memora AI</span>
              <span className="rounded-full border border-gold/30 bg-gold/10 px-2 py-0.5 font-mono text-[10px] text-gold">
                {effectiveMode === 'context' ? 'Current Context' : 'Entire Memora'}
              </span>
            </div>

            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => {
                  if (sendingRef.current) return;
                  setConversation(null);
                  setSendError(null);
                  localStorage.removeItem(ACTIVE_CONV_KEY);
                  window.dispatchEvent(new CustomEvent('memora:conversations-updated'));
                }}
                title="New Chat"
                className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-gold/10 hover:text-gold"
              >
                <MessageSquarePlus className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => window.dispatchEvent(new CustomEvent('memora:open-files'))}
                title="Import file"
                className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-gold/10 hover:text-gold"
              >
                <FileUp className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setExpanded((v) => !v)}
                title={expanded ? 'Compact drawer' : 'Expand view'}
                className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-gold/10 hover:text-gold"
              >
                {expanded ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
              </button>
              <button
                type="button"
                onClick={() => setOpen(false)}
                title="Close (preserves conversation)"
                className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-gold/10 hover:text-gold"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-2 text-[11px]">
            <span className="truncate text-[var(--text-muted)]">
              Route: <span className="font-mono text-gold">{contextInfo.route}</span>
            </span>
            <div className="flex rounded-lg border border-[var(--border-subtle)] p-0.5">
              <button
                type="button"
                disabled={!contextInfo.hasEntityContext}
                onClick={() => setModeOverride('context')}
                className={`rounded-md px-2 py-0.5 transition disabled:opacity-40 ${
                  effectiveMode === 'context' ? 'bg-gold/15 text-gold' : 'text-[var(--text-muted)]'
                }`}
              >
                Current Context
              </button>
              <button
                type="button"
                onClick={() => setModeOverride('global')}
                className={`rounded-md px-2 py-0.5 transition ${
                  effectiveMode === 'global' ? 'bg-gold/15 text-gold' : 'text-[var(--text-muted)]'
                }`}
              >
                Entire Memora
              </button>
            </div>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto p-4">
            {!conversation || conversation.messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center px-4">
                <Sparkles className="h-8 w-8 text-gold/80 mb-2" />
                <p className="font-heading text-sm font-semibold">Ask Memora from anywhere</p>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  Search websites, PDFs, OCR images, code, or paste URLs to save.
                </p>
              </div>
            ) : (
              conversation.messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
                >
                  <div
                    className={`max-w-[92%] rounded-2xl px-3.5 py-2.5 text-xs ${
                      msg.role === 'user'
                        ? 'border border-gold/35 bg-gold/15 whitespace-pre-wrap'
                        : 'border border-[var(--border-subtle)] bg-[var(--bg-elevated)]'
                    }`}
                  >
                    {msg.role === 'assistant' ? (
                      <MarkdownMessage content={msg.content} />
                    ) : (
                      msg.content
                    )}
                  </div>

                  {msg.role === 'assistant' &&
                    msg.payload?.type === 'capture_preview' &&
                    msg.payload.items && (
                      <BulkCapturePreviewCard initialItems={msg.payload.items} />
                    )}

                  {msg.role === 'assistant' &&
                    msg.payload?.type === 'confirm_delete' &&
                    msg.payload.item_id && (
                      <button
                        type="button"
                        onClick={() => handleConfirmDelete(msg.payload!.item_id!)}
                        className="mt-2 rounded-xl border border-rose-500/40 bg-rose-500/15 px-3 py-1 text-xs text-rose-300"
                      >
                        Confirm Remove
                      </button>
                    )}

                  {msg.sources && msg.sources.length > 0 && (
                    <div className="mt-2 grid w-full grid-cols-1 gap-1.5">
                      {msg.sources.map((src) => (
                        <Link
                          key={src.id}
                          to={`/resources/${src.id}`}
                          className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-2 text-xs hover:border-gold/45"
                        >
                          <span className="truncate font-medium">{src.title}</span>
                          <PlatformBadge platform={src.platform} />
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}

            {sending && (
              <div className="flex items-start">
                <div className="inline-flex items-center gap-2 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3.5 py-2.5 text-xs text-[var(--text-muted)]">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-gold" />
                  <span>Memora is thinking...</span>
                </div>
              </div>
            )}

            {sendError && (
              <div className="flex items-center justify-between gap-2 rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                <div className="flex items-center gap-1.5 min-w-0">
                  <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                  <span className="truncate">{sendError.text}</span>
                </div>
                <button
                  type="button"
                  onClick={() => handleSend(sendError.message, true)}
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-rose-400/40 px-2 py-0.5 text-[11px] hover:bg-rose-500/20"
                >
                  <RotateCcw className="h-3 w-3" /> Retry
                </button>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="flex items-end gap-2 border-t border-[var(--border-subtle)] p-3"
          >
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder="Ask anything or paste URLs..."
              className="monolith-input flex-1 resize-none px-3 py-2 text-xs"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="monolith-btn-primary p-2.5 disabled:opacity-50"
            >
              {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </button>
          </form>
        </div>
      )}
    </>
  );
};
