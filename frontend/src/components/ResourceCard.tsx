import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Circle, ExternalLink, StickyNote } from 'lucide-react';
import type { SavedItemSummary } from '../types';
import { PlatformBadge } from './PlatformBadge';
import { StatusBadge } from './StatusBadge';

interface Props {
  item: SavedItemSummary;
  view?: 'grid' | 'list';
  onToggleFinished?: (item: SavedItemSummary) => void;
}

export const ResourceCard: React.FC<Props> = ({ item, view = 'grid', onToggleFinished }) => {
  const [imgFailed, setImgFailed] = useState(false);
  const dateLabel = new Date(item.created_at).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
  });

  if (view === 'list') {
    return (
      <div className="monolith-card monolith-card-hover flex items-center justify-between gap-4 px-5 py-3.5">
        <div className="flex min-w-0 flex-1 items-center gap-4">
          {onToggleFinished && (
            <button
              onClick={() => onToggleFinished(item)}
              title={item.is_finished ? 'Mark unfinished' : 'Mark finished'}
              className="shrink-0 text-[var(--text-muted)] transition hover:text-gold"
            >
              {item.is_finished ? (
                <CheckCircle2 className="h-5 w-5 text-emerald-400" />
              ) : (
                <Circle className="h-5 w-5" />
              )}
            </button>
          )}
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/resources/${item.id}`}
                className="truncate font-heading text-base font-semibold hover:text-gold"
              >
                {item.title}
              </Link>
              <PlatformBadge platform={item.platform} />
              <StatusBadge status={item.processing_status} />
            </div>
            {item.user_note && (
              <p className="mt-1 truncate text-xs text-[var(--text-muted)]">
                Note: {item.user_note}
              </p>
            )}
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-3 text-xs text-[var(--text-muted)]">
          <span className="hidden sm:inline">{dateLabel}</span>
          <a
            href={item.url}
            target="_blank"
            rel="noreferrer"
            className="rounded-lg p-1.5 hover:bg-gold/10 hover:text-gold"
            title="Open original URL"
          >
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </div>
    );
  }

  return (
    <div className="monolith-card monolith-card-hover group flex h-full flex-col overflow-hidden">
      {item.thumbnail_url && !imgFailed ? (
        <Link to={`/resources/${item.id}`} className="block h-36 w-full overflow-hidden border-b border-[var(--border-subtle)] bg-black/40">
          <img
            src={item.thumbnail_url}
            alt={item.title}
            loading="lazy"
            className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.03]"
            onError={() => setImgFailed(true)}
          />
        </Link>
      ) : item.platform === 'github' ? (
        <Link
          to={`/resources/${item.id}`}
          className="flex h-24 w-full items-center justify-center border-b border-[var(--border-subtle)] bg-gradient-to-br from-gold/10 via-black/40 to-transparent"
        >
          <svg viewBox="0 0 24 24" className="h-8 w-8 text-gold/75" fill="currentColor" aria-label="GitHub Repository">
            <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
          </svg>
        </Link>
      ) : null}
      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-center justify-between gap-2">
          <PlatformBadge platform={item.platform} />
          <div className="flex items-center gap-2">
            <StatusBadge status={item.processing_status} />
            {onToggleFinished && (
              <button
                onClick={() => onToggleFinished(item)}
                title={item.is_finished ? 'Mark unfinished' : 'Mark finished'}
                className="text-[var(--text-muted)] transition hover:text-gold"
              >
                {item.is_finished ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                ) : (
                  <Circle className="h-4 w-4" />
                )}
              </button>
            )}
          </div>
        </div>

        <Link
          to={`/resources/${item.id}`}
          className="mt-3 line-clamp-2 font-heading text-lg font-semibold leading-snug transition group-hover:text-gold"
        >
          {item.title}
        </Link>

        {item.user_note && (
          <div className="mt-3 flex items-start gap-2 rounded-xl border border-gold/20 bg-gold/5 px-3 py-2 text-xs">
            <StickyNote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold" />
            <p className="line-clamp-2 text-[var(--text-primary)]">{item.user_note}</p>
          </div>
        )}

        {item.ai_summary && (
          <p className="mt-3 line-clamp-2 text-xs leading-relaxed text-[var(--text-muted)]">
            {item.ai_summary}
          </p>
        )}

        <div className="mt-auto pt-4">
          {item.tags.length > 0 && (
            <div className="mb-3 flex flex-wrap gap-1.5">
              {item.tags.slice(0, 4).map((t) => (
                <span
                  key={t.id}
                  className="rounded-md border border-[var(--border-subtle)] px-2 py-0.5 font-mono text-[11px] text-[var(--text-muted)]"
                >
                  #{t.name}
                </span>
              ))}
            </div>
          )}
          <div className="flex items-center justify-between border-t border-[var(--border-subtle)] pt-3 text-xs text-[var(--text-muted)]">
            <span>{dateLabel}</span>
            <a
              href={item.url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 hover:text-gold"
            >
              Open <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};
