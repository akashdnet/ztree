import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { Activity, Database, Server, Globe } from 'lucide-react';
import { fetchHealth } from './api/client';

export function App(): React.ReactElement {
  const { t, i18n } = useTranslation();

  const { data, error, isLoading, isError } = useQuery({
    queryKey: ['health'],
    queryFn: fetchHealth,
    refetchInterval: 10000,
  });

  const toggleLanguage = () => {
    const nextLang = i18n.language.startsWith('en') ? 'bn' : 'en';
    i18n.changeLanguage(nextLang);
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-900 text-slate-900 dark:text-slate-100 flex flex-col">
      {/* Top Header */}
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 px-6 py-4 flex items-center justify-between shadow-sm">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white font-bold text-lg shadow-sm">
            PG
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-white">
              {t('app.title')}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('app.subtitle')}
            </p>
          </div>
        </div>

        <button
          onClick={toggleLanguage}
          className="flex items-center space-x-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
        >
          <Globe className="w-3.5 h-3.5" />
          <span>{i18n.language.startsWith('en') ? 'বাংলা' : 'English'}</span>
        </button>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-4xl w-full mx-auto p-6 md:p-10 flex flex-col justify-center">
        <div className="bg-white dark:bg-slate-950 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm p-8">
          <div className="flex items-center justify-between pb-6 border-b border-slate-100 dark:border-slate-800">
            <div>
              <h2 className="text-lg font-semibold flex items-center gap-2">
                <Activity className="w-5 h-5 text-blue-500" />
                {t('app.system_status')}
              </h2>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                Phase 0 Scaffold Verification
              </p>
            </div>
            {isLoading ? (
              <span className="px-3 py-1 text-xs rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 font-medium">
                {t('app.checking')}
              </span>
            ) : isError ? (
              <span className="px-3 py-1 text-xs rounded-full bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 font-medium">
                {t('app.api_error')}
              </span>
            ) : (
              <span className="px-3 py-1 text-xs rounded-full bg-emerald-100 dark:bg-emerald-900/30 text-emerald-600 dark:text-emerald-400 font-medium">
                {t('app.api_connected')}
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-6">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
                <Server className="w-4 h-4 text-slate-400" />
                Backend API
              </div>
              <div className="text-base font-semibold">
                {isLoading ? '...' : isError ? 'Offline' : data?.status ?? 'Unknown'}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
                <Database className="w-4 h-4 text-slate-400" />
                {t('app.db_status')}
              </div>
              <div className="text-base font-semibold capitalize">
                {isLoading ? '...' : isError ? 'Unknown' : data?.db ?? 'Unknown'}
              </div>
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2 text-xs font-medium text-slate-500 dark:text-slate-400 mb-1">
                <Activity className="w-4 h-4 text-slate-400" />
                {t('app.version')}
              </div>
              <div className="text-base font-semibold">
                {isLoading ? '...' : isError ? '-' : data?.version ?? '-'}
              </div>
            </div>
          </div>

          {isError && (
            <div className="mt-6 p-4 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-900/50 text-xs text-red-600 dark:text-red-400">
              Error details: {(error as Error)?.message || 'Could not reach backend'}
            </div>
          )}
        </div>
      </main>

      <footer className="text-center py-4 text-xs text-slate-400 dark:text-slate-600 border-t border-slate-200 dark:border-slate-800">
        Personal Graph — Zero-budget, private single-owner intelligence graph
      </footer>
    </div>
  );
}
export default App;
