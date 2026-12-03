import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useQuery } from '@tanstack/react-query';
import { ClipboardList, RefreshCw, Clock, Filter, Loader2 } from 'lucide-react';
import { activityApi, type ActivityLogItem } from '../api/client';

const ENTITY_OPTIONS = [
  'person',
  'relationship',
  'family_group',
  'group_member',
  'group_link',
  'institution',
  'note',
  'auth',
  'backup',
  'sync',
  'system',
];

function getActionBadgeStyle(action: string): string {
  if (action.includes('delete') || action === 'remove_member' || action === 'reset_data') {
    return 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300';
  }
  if (action.includes('create') || action === 'add_member' || action === 'restore') {
    return 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300';
  }
  if (action.includes('update') || action === 'move_member' || action === 'merge') {
    return 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300';
  }
  if (action.includes('backup') || action.includes('sync')) {
    return 'bg-indigo-100 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300';
  }
  return 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300';
}

export function ActivityLogPage(): React.ReactElement {
  const { t, i18n } = useTranslation();
  const [entityFilter, setEntityFilter] = useState<string>('');
  const [limit, setLimit] = useState<number>(50);

  const { data, isLoading, isFetching, refetch } = useQuery({
    queryKey: ['activity-logs', entityFilter, limit],
    queryFn: () =>
      activityApi.list({
        entity_type: entityFilter || undefined,
        limit,
        offset: 0,
      }),
    staleTime: 10000,
  });

  const items: ActivityLogItem[] = data?.items || [];
  const total = data?.total || 0;

  const formatTimestamp = (iso: string) => {
    try {
      const dt = new Date(iso);
      return dt.toLocaleString(i18n.language === 'bn' ? 'bn-BD' : 'en-US', {
        year: 'numeric',
        month: 'short',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      });
    } catch {
      return iso;
    }
  };

  return (
    <div className="space-y-6 pb-16">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-950/60 dark:text-blue-400">
            <ClipboardList className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
              {t('activity.title')}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('activity.subtitle')}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-1.5 self-start rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800 transition"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin text-blue-600' : ''}`} />
          <span>{t('activity.refresh')}</span>
        </button>
      </div>

      {/* Filters & Summary */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-slate-400" />
          <label htmlFor="entity-filter" className="text-xs font-medium text-slate-600 dark:text-slate-400">
            {t('activity.filter_entity')}:
          </label>
          <select
            id="entity-filter"
            value={entityFilter}
            onChange={(e) => {
              setEntityFilter(e.target.value);
              setLimit(50);
            }}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            <option value="">{t('activity.all_entities')}</option>
            {ENTITY_OPTIONS.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        </div>

        <div className="text-xs font-medium text-slate-500 dark:text-slate-400">
          {t('activity.total_records')}:{' '}
          <span className="font-bold text-slate-900 dark:text-white">{total}</span>
        </div>
      </div>

      {/* Log List */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-950 overflow-hidden">
        {isLoading ? (
          <div className="flex h-48 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
          </div>
        ) : items.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-400">
            {t('activity.empty')}
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800/80">
            {items.map((item) => (
              <div
                key={item.id}
                className="flex flex-col gap-2 p-4 hover:bg-slate-50/70 dark:hover:bg-slate-900/40 sm:flex-row sm:items-center sm:justify-between transition"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={`inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide ${getActionBadgeStyle(item.action)}`}
                    >
                      {item.action}
                    </span>
                    <span className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      {item.entity_type}
                    </span>
                    <span className="text-sm font-medium text-slate-900 dark:text-white">
                      {item.summary}
                    </span>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
                    {item.entity_id && (
                      <span className="font-mono">ID: {item.entity_id}</span>
                    )}
                    {item.request_id && (
                      <span className="font-mono">Req: {item.request_id.slice(0, 8)}</span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400 shrink-0">
                  <Clock className="h-3.5 w-3.5 text-slate-400" />
                  <span>{formatTimestamp(item.created_at)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {items.length < total && (
        <div className="flex justify-center">
          <button
            type="button"
            onClick={() => setLimit((prev) => prev + 50)}
            className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            {t('activity.load_more')}
          </button>
        </div>
      )}
    </div>
  );
}
