import React from 'react';
import {
  BookOpen,
  Code2,
  FileSpreadsheet,
  FileText,
  Globe,
  Image,
  Instagram,
  Linkedin,
  Wrench,
  Youtube,
} from 'lucide-react';

const PLATFORM_META: Record<
  string,
  { label: string; icon: React.ComponentType<{ className?: string }>; tone: string }
> = {
  github: { label: 'GitHub', icon: Code2, tone: 'text-gold border-gold/30 bg-gold/10' },
  youtube: { label: 'YouTube', icon: Youtube, tone: 'text-rose-400 border-rose-400/30 bg-rose-400/10' },
  instagram: { label: 'Instagram', icon: Instagram, tone: 'text-fuchsia-400 border-fuchsia-400/30 bg-fuchsia-400/10' },
  linkedin: { label: 'LinkedIn', icon: Linkedin, tone: 'text-sky-400 border-sky-400/30 bg-sky-400/10' },
  docs: { label: 'Docs', icon: BookOpen, tone: 'text-emerald-400 border-emerald-400/30 bg-emerald-400/10' },
  tool: { label: 'Dev Tool', icon: Wrench, tone: 'text-amber-300 border-amber-300/30 bg-amber-300/10' },
  article: { label: 'Article', icon: FileText, tone: 'text-indigo-300 border-indigo-300/30 bg-indigo-300/10' },
  pdf: { label: 'PDF', icon: FileText, tone: 'text-rose-300 border-rose-300/30 bg-rose-300/10' },
  image: { label: 'Image', icon: Image, tone: 'text-violet-300 border-violet-300/30 bg-violet-300/10' },
  document: { label: 'Document', icon: FileText, tone: 'text-sky-300 border-sky-300/30 bg-sky-300/10' },
  spreadsheet: { label: 'Sheet', icon: FileSpreadsheet, tone: 'text-emerald-300 border-emerald-300/30 bg-emerald-300/10' },
  code: { label: 'Code', icon: Code2, tone: 'text-gold border-gold/30 bg-gold/10' },
  file: { label: 'File', icon: FileText, tone: 'text-stone border-stone/30 bg-stone/10' },
  website: { label: 'Website', icon: Globe, tone: 'text-stone border-stone/30 bg-stone/10' },
  other: { label: 'Web', icon: Globe, tone: 'text-stone border-stone/30 bg-stone/10' },
};

export const PlatformBadge: React.FC<{ platform: string }> = ({ platform }) => {
  const meta = PLATFORM_META[platform] || PLATFORM_META.other;
  const Icon = meta.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${meta.tone}`}
    >
      <Icon className="h-3.5 w-3.5" />
      {meta.label}
    </span>
  );
};
