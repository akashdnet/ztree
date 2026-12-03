import React from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { Sun, Moon, Globe, LogOut, Search, Menu, X, ShieldCheck } from 'lucide-react';
import { useAuthStore } from '../../stores/authStore';
import { useThemeStore } from '../../stores/themeStore';

interface HeaderProps {
  onToggleSidebar?: () => void;
  isSidebarOpen?: boolean;
  onOpenSearch?: () => void;
}

export function Header({ onToggleSidebar, isSidebarOpen, onOpenSearch }: HeaderProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const { user, logout } = useAuthStore();
  const { theme, toggleTheme } = useThemeStore();

  const toggleLanguage = () => {
    const nextLang = i18n.language.startsWith('en') ? 'bn' : 'en';
    i18n.changeLanguage(nextLang);
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-slate-200 bg-white/95 px-4 shadow-sm backdrop-blur dark:border-slate-800 dark:bg-slate-950/95 sm:px-6">
      {/* Left: Mobile hamburger & Brand */}
      <div className="flex items-center gap-3">
        {onToggleSidebar && (
          <button
            type="button"
            onClick={onToggleSidebar}
            aria-label="Toggle Navigation"
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800 lg:hidden"
          >
            {isSidebarOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        )}

        <div
          onClick={() => navigate('/')}
          className="flex cursor-pointer items-center gap-2.5 transition hover:opacity-90"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 font-bold text-white shadow-sm">
            PG
          </div>
          <div className="hidden sm:block">
            <div className="text-base font-bold tracking-tight text-slate-900 dark:text-white leading-tight">
              {t('app.title')}
            </div>
            <div className="text-[10px] text-slate-500 dark:text-slate-400 leading-none">
              {t('app.subtitle')}
            </div>
          </div>
        </div>
      </div>

      {/* Center: Omni Search Trigger */}
      <div className="flex-1 max-w-md mx-2 sm:mx-4 min-w-0">
        <button
          type="button"
          onClick={onOpenSearch || (() => navigate('/search'))}
          className="w-full flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs text-slate-500 hover:border-blue-400 hover:bg-white dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400 dark:hover:border-blue-500 transition shadow-inner"
        >
          <span className="flex items-center gap-2 truncate">
            <Search className="h-4 w-4 text-slate-400" />
            <span className="truncate">{t('search.omni_placeholder')}</span>
          </span>
          <kbd className="hidden sm:inline-flex items-center rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400">
            Ctrl+K
          </kbd>
        </button>
      </div>

      {/* Right Actions: Lang, Theme, User, Logout */}
      <div className="flex items-center gap-1.5 sm:gap-2">
        <button
          type="button"
          onClick={toggleLanguage}
          title="Toggle Language"
          className="flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-800 transition"
        >
          <Globe className="h-3.5 w-3.5" />
          <span className="text-[11px] font-semibold">
            {i18n.language.startsWith('en') ? 'বাং' : 'EN'}
          </span>
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          title="Toggle Theme"
          className="rounded-lg border border-slate-200 p-1.5 text-slate-700 hover:bg-slate-100 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-800 transition"
        >
          {theme === 'dark' ? (
            <Sun className="h-4 w-4 text-amber-400" />
          ) : (
            <Moon className="h-4 w-4 text-slate-600" />
          )}
        </button>

        {user && (
          <div className="flex items-center gap-2 pl-2 border-l border-slate-200 dark:border-slate-800">
            <span className="hidden md:inline-flex items-center gap-1.5 text-xs font-medium text-slate-700 dark:text-slate-300">
              <ShieldCheck className="h-4 w-4 text-emerald-500" />
              {user.username}
            </span>
            <button
              type="button"
              onClick={handleLogout}
              title={t('nav.logout')}
              className="rounded-lg p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600 dark:text-slate-400 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
