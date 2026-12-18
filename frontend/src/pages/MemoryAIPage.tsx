import React, { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  Loader2,
  MessageSquarePlus,
  RotateCcw,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import type { ChatMessage, Conversation } from '../types';
import { PlatformBadge } from '../components/PlatformBadge';
import { MarkdownMessage } from '../components/MarkdownMessage';
import { BulkCapturePreviewCard } from '../components/BulkCapturePreviewCard';

const SUGGESTED_QUESTIONS = [
  'Did I save anything about Cursor?',
  'Show me the GitHub projects I wanted to clone.',
  'What did I save about dark mode?',
  'Show me unfinished projects.',
];

const ACTIVE_CONV_KEY = 'memora-active-conv-id';

export const MemoryAIPage: React.FC = () => {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [active, setActive] = useState<Conversation | null>(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<{ text: string; message: string } | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const sendingRef = useRef(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const loadConvs = async (preferId?: string | null) => {
    const list = await api.listConversations();
    setConversations(list);
    const targetId = preferId !== undefined ? preferId : localStorage.getItem(ACTIVE_CONV_KEY);
    if (targetId) {
      const found = list.find((c) => c.id === targetId);
      if (found) {
        setActive(found);
        return;
      }
    }
    if (preferId === null) {
      setActive(null);
      return;
    }
    if (list.length > 0 && !active) {
      setActive(list[0]);
      localStorage.setItem(ACTIVE_CONV_KEY, list[0].id);
    }
  };

  useEffect(() => {
    loadConvs();
    const onSync = () => {
      loadConvs();
    };
    window.addEventListener('memora:conversations-updated', onSync);
    return () => window.removeEventListener('memora:conversations-updated', onSync);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [active?.messages?.length, sending, sendError]);

  const handleNewChat = () => {
    if (sendingRef.current) return;
    setActive(null);
    setSendError(null);
    localStorage.removeItem(ACTIVE_CONV_KEY);
    window.dispatchEvent(new CustomEvent('memora:conversations-updated'));
  };

  const handleSelectConv = (conv: Conversation) => {
    if (sendingRef.current) return;
    setActive(conv);
    setSendError(null);
    localStorage.setItem(ACTIVE_CONV_KEY, conv.id);
    window.dispatchEvent(new CustomEvent('memora:conversations-updated'));
  };

  const handleSend = async (promptText?: string, isRetry = false) => {
    const text = (promptText ?? input).trim();
    if (!text || sendingRef.current) return;

    sendingRef.current = true;
    setSending(true);
    setSendError(null);
    if (!promptText && !isRetry) setInput('');

    const targetConvId = active?.id || null;

    if (!isRetry) {
      const optimisticMsg: ChatMessage = {
        id: `temp-user-${Date.now()}`,
        role: 'user',
        content: text,
        sources: [],
        created_at: new Date().toISOString(),
      };
      setActive((prev) =>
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
        retrieval_mode: 'global',
        context_route: '/memory-ai',
      });
      setActive(updated);
      localStorage.setItem(ACTIVE_CONV_KEY, updated.id);
      const list = await api.listConversations();
      setConversations(list);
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
        conversation_id: active?.id || null,
        message: 'Confirm removal',
        confirm_action: { type: 'delete_item', item_id: itemId },
      });
      setActive(updated);
      const list = await api.listConversations();
      setConversations(list);
      window.dispatchEvent(new CustomEvent('memora:conversations-updated'));
    } finally {
      sendingRef.current = false;
      setSending(false);
    }
  };

  const handleDeleteConv = async (id: string) => {
    await api.deleteConversation(id);
    setConfirmDeleteId(null);
    if (active?.id === id) {
      setActive(null);
      localStorage.removeItem(ACTIVE_CONV_KEY);
    }
    const list = await api.listConversations();
    setConversations(list);
    if (active?.id === id && list.length > 0) {
      setActive(list[0]);
      localStorage.setItem(ACTIVE_CONV_KEY, list[0].id);
    }
    window.dispatchEvent(new CustomEvent('memora:conversations-updated'));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-heading text-3xl font-bold">Memory AI</h1>
          <p className="mt-1 text-sm text-[var(--text-muted)]">
            Ask questions, capture links, and manage your saved resources conversationally.
          </p>
        </div>
        <button
          type="button"
          onClick={handleNewChat}
          className="monolith-btn-primary inline-flex items-center gap-2 px-4 py-2.5 text-sm"
        >
          <MessageSquarePlus className="h-4 w-4" />
          New Chat
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Sidebar: Conversation History */}
        <div className="monolith-card p-4 space-y-3 lg:col-span-3">
          <button
            type="button"
            onClick={handleNewChat}
            className="monolith-btn-ghost flex w-full items-center justify-center gap-2 py-2.5 text-sm font-medium"
          >
            <MessageSquarePlus className="h-4 w-4 text-gold" />
            New Chat
          </button>

          <div className="space-y-1.5 pt-2 max-h-[460px] overflow-y-auto">
            {conversations.length === 0 ? (
              <p className="px-2 text-xs text-[var(--text-muted)]">No previous conversations yet.</p>
            ) : (
              conversations.map((conv) => (
                <div key={conv.id} className="space-y-1">
                  <div
                    onClick={() => handleSelectConv(conv)}
                    className={`flex cursor-pointer items-center justify-between gap-2 rounded-xl border px-3 py-2 text-xs transition ${
                      active?.id === conv.id
                        ? 'border-gold/50 bg-gold/15 text-gold'
                        : 'border-[var(--border-subtle)] hover:border-gold/30'
                    }`}
                  >
                    <span className="truncate font-medium">{conv.title}</span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setConfirmDeleteId(confirmDeleteId === conv.id ? null : conv.id);
                      }}
                      title="Delete conversation"
                      className="shrink-0 text-[var(--text-muted)] hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  {confirmDeleteId === conv.id && (
                    <div className="flex items-center justify-between gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-[11px]">
                      <span className="text-rose-300">Delete chat?</span>
                      <div className="flex gap-1.5">
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="text-[var(--text-muted)] hover:underline"
                        >
                          Cancel
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteConv(conv.id)}
                          className="font-semibold text-rose-400 hover:underline"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        </div>

        {/* Main Chat Area */}
        <div className="monolith-card flex min-h-[540px] max-h-[75vh] flex-col p-5 lg:col-span-9">
          <div className="flex-1 space-y-4 overflow-y-auto pr-1">
            {!active || active.messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center py-12 text-center">
                <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-gold/30 bg-gold/10 text-gold">
                  <Sparkles className="h-6 w-6" />
                </div>
                <h2 className="font-heading text-xl font-semibold">Ask your internet memory</h2>
                <p className="mt-2 max-w-md text-sm text-[var(--text-muted)]">
                  Every answer retrieves real records from your SQLite vault and cites exact sources.
                </p>
                <div className="mt-6 flex flex-wrap justify-center gap-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => handleSend(q)}
                      className="monolith-btn-ghost px-3.5 py-2 text-xs"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              active.messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
                >
                  <div
                    className={`max-w-2xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      msg.role === 'user'
                        ? 'border border-gold/35 bg-gold/15 text-[var(--text-primary)] whitespace-pre-wrap'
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
                      <div className="mt-2.5 flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => handleConfirmDelete(msg.payload!.item_id!)}
                          disabled={sending}
                          className="rounded-xl border border-rose-500/40 bg-rose-500/15 px-3.5 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/25 disabled:opacity-50"
                        >
                          Confirm Remove
                        </button>
                      </div>
                    )}

                  {msg.sources && msg.sources.length > 0 && (
                    <div className="mt-2.5 grid w-full max-w-2xl grid-cols-1 gap-2 sm:grid-cols-2">
                      {msg.sources.map((src) => (
                        <Link
                          key={src.id}
                          to={`/resources/${src.id}`}
                          className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-3 text-xs transition hover:border-gold/45"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <PlatformBadge platform={src.platform} />
                            <span className="font-mono text-[10px] text-[var(--text-muted)]">
                              Source
                            </span>
                          </div>
                          <p className="mt-1.5 line-clamp-1 font-heading font-semibold">{src.title}</p>
                          {src.match_reason && (
                            <p className="mt-1 line-clamp-1 font-mono text-[10px] text-gold">
                              Matched: {src.match_reason}
                            </p>
                          )}
                          {src.user_note && (
                            <p className="mt-1 line-clamp-1 text-[var(--text-muted)]">
                              Note: {src.user_note}
                            </p>
                          )}
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}

            {sending && (
              <div className="flex items-start">
                <div className="inline-flex items-center gap-2 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-4 py-3 text-xs text-[var(--text-muted)]">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-gold" />
                  <span>Memora is thinking...</span>
                </div>
              </div>
            )}

            {sendError && (
              <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-500/35 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-300">
                <div className="flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 shrink-0" />
                  <span>{sendError.text}</span>
                </div>
                <button
                  type="button"
                  onClick={() => handleSend(sendError.message, true)}
                  className="inline-flex items-center gap-1 rounded-lg border border-rose-400/40 px-2.5 py-1 font-medium hover:bg-rose-500/20"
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
            className="mt-4 flex items-end gap-2.5 border-t border-[var(--border-subtle)] pt-4"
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
              placeholder="Ask Memory AI or paste URLs to save (Shift+Enter for new line)..."
              className="monolith-input flex-1 resize-none px-4 py-2.5 text-sm"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="monolith-btn-primary inline-flex items-center gap-2 px-5 py-2.5 text-sm disabled:opacity-50"
            >
              {sending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};
