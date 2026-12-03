import React from 'react';
import { useTranslation } from 'react-i18next';
import { NavLink } from 'react-router-dom';
import {
  Rss,
  Users,
  Building2,
  FolderTree,
  Share2,
  Scale,
  Search,
  Settings,
  ShieldAlert,
  ClipboardList,
} from 'lucide-react';
import clsx from 'clsx';

interface SidebarProps {
  isOpen?: boolean;
  onClose?: () => void;
}

export function Sidebar({ isOpen, onClose }: SidebarProps): React.ReactElement {
  const { t } = useTranslation();

  const navItems = [
    { to: '/', label: t('nav.feed'), icon: Rss },
    { to: '/persons', label: t('nav.people'), icon: Users },
    { to: '/institutions', label: t('nav.institutions'), icon: Building2 },
    { to: '/groups', label: t('nav.groups'), icon: FolderTree },
    { to: '/graph', label: t('nav.graph'), icon: Share2 },
    { to: '/decision', label: t('nav.decision'), icon: Scale },
    { to: '/alerts', label: t('nav.alerts', 'সতর্কতা ও গোয়েন্দা'), icon: ShieldAlert },
    { to: '/search', label: t('nav.search'), icon: Search },
    { to: '/activity', label: t('nav.activity', 'কাজের লগ'), icon: ClipboardList },
    { to: '/settings', label: t('nav.settings'), icon: Settings },
  ];

  return (
    <>
      {/* Mobile backdrop */}
      {isOpen && (
        <div
          onClick={onClose}
          className="fixed inset-0 z-30 bg-black/40 backdrop-blur-sm lg:hidden"
        />
      )}

      {/* Sidebar navigation */}
      <aside
        className={clsx(
          'fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white pt-16 transition-transform duration-200 ease-in-out dark:border-slate-800 dark:bg-slate-950 lg:static lg:translate-x-0',
          isOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div className="flex flex-1 flex-col justify-between overflow-y-auto px-4 py-6">
          <nav className="space-y-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => onClose && onClose()}
                  className={({ isActive }) =>
                    clsx(
                      'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition',
                      isActive
                        ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-400 font-semibold'
                        : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-900 dark:hover:text-slate-200'
                    )
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          <div className="pt-6 border-t border-slate-100 dark:border-slate-800/80">
            <div className="rounded-xl bg-slate-50 p-3 text-xs text-slate-500 dark:bg-slate-900/50 dark:text-slate-400">
              <div className="font-semibold text-slate-700 dark:text-slate-300">
                Personal Graph
              </div>
              <div className="text-[11px] mt-0.5">Private Single-Owner CRM</div>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
