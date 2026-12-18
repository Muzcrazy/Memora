import React, { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Archive,
  FileUp,
  FolderKanban,
  Home,
  Moon,
  Plus,
  Settings,
  Sparkles,
  Sun,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import { QuickCaptureModal } from './QuickCaptureModal';
import { AddFilesModal } from './AddFilesModal';
import { GlobalAssistantDrawer } from './GlobalAssistantDrawer';

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/vault', label: 'My Vault', icon: Archive },
  { to: '/collections', label: 'Collections', icon: FolderKanban },
  { to: '/memory-ai', label: 'Memory AI', icon: Sparkles },
  { to: '/settings', label: 'Settings', icon: Settings },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { theme, toggleTheme } = useTheme();
  const [captureOpen, setCaptureOpen] = useState(false);
  const [filesOpen, setFilesOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    const onOpenCapture = () => setCaptureOpen(true);
    const onOpenFiles = () => setFilesOpen(true);
    window.addEventListener('memora:open-capture', onOpenCapture);
    window.addEventListener('memora:open-files', onOpenFiles);
    return () => {
      window.removeEventListener('memora:open-capture', onOpenCapture);
      window.removeEventListener('memora:open-files', onOpenFiles);
    };
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Glassmorphism Title Bar */}
      <header className="monolith-glass-bar sticky top-0 z-40">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link to="/" className="flex items-center gap-3 group">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-gold/40 bg-gradient-to-br from-gold-bright/20 via-gold/10 to-transparent shadow-gold-sm transition group-hover:border-gold">
              <span className="font-heading text-lg font-bold text-gold">M</span>
            </div>
            <div>
              <span className="font-heading text-lg font-bold tracking-tight">Memora</span>
              <span className="ml-2 hidden rounded-full border border-gold/25 bg-gold/10 px-2 py-0.5 font-mono text-[10px] uppercase tracking-widest text-gold sm:inline-block">
                Local-First
              </span>
            </div>
          </Link>

          <nav className="hidden items-center gap-1 md:flex">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  `inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium transition ${
                    isActive
                      ? 'border border-gold/35 bg-gold/15 text-gold shadow-gold-sm'
                      : 'text-[var(--text-muted)] hover:bg-gold/5 hover:text-[var(--text-primary)]'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              className="monolith-btn-ghost flex h-9 w-9 items-center justify-center"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4 text-gold" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              onClick={() => setFilesOpen(true)}
              className="monolith-btn-ghost inline-flex items-center gap-1.5 px-3.5 py-2 text-sm"
            >
              <FileUp className="h-4 w-4 text-gold" />
              <span className="hidden sm:inline">Add Files</span>
            </button>
            <button
              onClick={() => setCaptureOpen(true)}
              className="monolith-btn-primary inline-flex items-center gap-1.5 px-4 py-2 text-sm"
            >
              <Plus className="h-4 w-4" />
              <span>Add Resource</span>
            </button>
          </div>
        </div>

        {/* Mobile navigation */}
        <div className="flex items-center gap-1 overflow-x-auto border-t border-[var(--border-subtle)] px-3 py-2 md:hidden">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium ${
                  isActive
                    ? 'bg-gold/15 text-gold border border-gold/30'
                    : 'text-[var(--text-muted)]'
                }`
              }
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </NavLink>
          ))}
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 animate-fade-in">
        {children}
      </main>

      <QuickCaptureModal
        open={captureOpen}
        onClose={() => setCaptureOpen(false)}
        onCaptured={(itemId) => navigate(`/resources/${itemId}`)}
      />

      <AddFilesModal
        open={filesOpen}
        onClose={() => setFilesOpen(false)}
        onImported={(itemId) => navigate(`/resources/${itemId}`)}
      />

      <GlobalAssistantDrawer />
    </div>
  );
};
