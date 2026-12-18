import React from 'react';
import { Sparkles } from 'lucide-react';

export const EmptyState: React.FC<{
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  icon?: React.ReactNode;
}> = ({ title, description, actionLabel, onAction, icon }) => {
  return (
    <div className="monolith-card flex flex-col items-center justify-center px-6 py-16 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl border border-gold/25 bg-gold/10 text-gold shadow-gold-sm">
        {icon || <Sparkles className="h-6 w-6" />}
      </div>
      <h3 className="font-heading text-xl font-semibold">{title}</h3>
      <p className="mt-2 max-w-md text-sm text-[var(--text-muted)]">{description}</p>
      {actionLabel && onAction && (
        <button onClick={onAction} className="monolith-btn-primary mt-6 px-5 py-2.5 text-sm">
          {actionLabel}
        </button>
      )}
    </div>
  );
};
