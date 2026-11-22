import React from 'react';
import { useTranslation } from 'react-i18next';
import {
  Pin,
  CheckCircle2,
  Calendar,
  DollarSign,
  ArrowUpRight,
  ArrowDownLeft,
  Building2,
  FolderTree,
  User,
} from 'lucide-react';
import type { FeedItemResponse } from '../../api/client';

interface FeedCardProps {
  item: FeedItemResponse;
  onPin: (id: string) => void;
  onResolve: (id: string) => void;
}

export function FeedCard({ item, onPin, onResolve }: FeedCardProps): React.ReactElement {
  const { t } = useTranslation();

  const isResolved = Boolean(item.is_resolved);

  const getTargetHref = () => {
    if (item.target_type === 'institution') return `/institutions/${item.target_id}`;
    if (item.target_type === 'group') return `/groups/${item.target_id}`;
    return `/persons/${item.target_id}`;
  };

  const TargetIcon =
    item.target_type === 'institution'
      ? Building2
      : item.target_type === 'group'
      ? FolderTree
      : User;

  // Render note body with clickable mention tokens
  const renderBody = (body: string) => {
    const parts = [];
    const mentionRegex = /@\[(person|institution|group):([a-f0-9-]+)\]\(([^)]+)\)/g;
    let lastIndex = 0;
    let match;

    while ((match = mentionRegex.exec(body)) !== null) {
      if (match.index > lastIndex) {
        parts.push(body.slice(lastIndex, match.index));
      }
      const [, entityType, id, name] = match;
      const href =
        entityType === 'person'
          ? `/persons/${id}`
          : entityType === 'institution'
          ? `/institutions/${id}`
          : `/groups/${id}`;

      parts.push(
        <a
          key={`${match.index}-${id}`}
          href={href}
          className="inline-flex items-center rounded bg-blue-100 px-1.5 py-0.5 text-xs font-semibold text-blue-700 hover:bg-blue-200 dark:bg-blue-950 dark:text-blue-300 dark:hover:bg-blue-900 transition"
        >
          @{name}
        </a>
      );
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < body.length) {
      parts.push(body.slice(lastIndex));
    }

    return parts;
  };

  return (
    <div
      className={`group relative rounded-3xl border p-5 shadow-sm transition ${
        item.is_pinned
          ? 'border-blue-300 bg-blue-50/20 dark:border-blue-900 dark:bg-blue-950/20'
          : isResolved
          ? 'border-slate-200 bg-slate-50/60 opacity-70 dark:border-slate-800 dark:bg-slate-900/30'
          : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950'
      }`}
    >
      {/* Top row: Target info & actions */}
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex items-center gap-3">
          {item.target_thumb_url ? (
            <img
              src={item.target_thumb_url}
              alt={item.target_name || ''}
              className="h-10 w-10 rounded-2xl object-cover ring-2 ring-slate-100 dark:ring-slate-800"
            />
          ) : (
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300">
              <TargetIcon className="h-5 w-5" />
            </div>
          )}

          <div>
            <a
              href={getTargetHref()}
              className="text-sm font-bold text-slate-900 hover:text-blue-600 dark:text-white dark:hover:text-blue-400 transition"
            >
              {item.target_name || item.target?.name || 'টার্গেট'}
            </a>
            <div className="flex items-center gap-2 text-[10px] text-slate-400">
              <span>{item.target_type}</span>
              <span>•</span>
              <span>{new Date(item.created_at).toLocaleDateString('bn-BD')}</span>
            </div>
          </div>
        </div>

        {/* Pin and Resolve actions */}
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onPin(item.id)}
            title={item.is_pinned ? t('feed.unpin') : t('feed.pin')}
            className={`rounded-xl p-1.5 transition ${
              item.is_pinned
                ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/60 dark:text-blue-300'
                : 'text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            <Pin className="h-4 w-4" />
          </button>

          <button
            type="button"
            onClick={() => onResolve(item.id)}
            title={t('feed.resolve')}
            className={`rounded-xl p-1.5 transition ${
              isResolved
                ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                : 'text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
            }`}
          >
            <CheckCircle2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Badges row */}
      <div className="flex flex-wrap items-center gap-1.5 mb-3">
        {/* Priority badge */}
        <span
          className={`rounded-lg px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
            item.priority === 'urgent'
              ? 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
              : item.priority === 'important'
              ? 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
              : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
          }`}
        >
          {item.priority}
        </span>

        {/* Category badge */}
        <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
          {item.category}
        </span>

        {/* Money chip */}
        {item.amount && (
          <span
            className={`inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-[10px] font-bold ${
              item.money_direction === 'receivable'
                ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                : 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300'
            }`}
          >
            <DollarSign className="h-3 w-3" />
            <span>৳{Number(item.amount).toLocaleString()}</span>
            {item.money_direction === 'receivable' ? (
              <ArrowUpRight className="h-3 w-3" />
            ) : (
              <ArrowDownLeft className="h-3 w-3" />
            )}
            <span>
              {item.money_direction === 'receivable'
                ? 'দিয়েছি (প্রাপ্য)'
                : 'পেয়েছি (দেয়)'}
            </span>
          </span>
        )}

        {/* Due date */}
        {item.due_date && (
          <span className="inline-flex items-center gap-1 rounded-lg bg-purple-100 px-2 py-0.5 text-[10px] font-medium text-purple-800 dark:bg-purple-950 dark:text-purple-300">
            <Calendar className="h-3 w-3" />
            <span>{item.due_date.slice(0, 10)}</span>
          </span>
        )}

        {item.is_pinned && (
          <span className="inline-flex items-center gap-1 text-[10px] font-bold text-blue-600 dark:text-blue-400">
            <Pin className="h-3 w-3 fill-current" />
            <span>পিন করা</span>
          </span>
        )}

        {isResolved && (
          <span className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-600 dark:text-emerald-400">
            <CheckCircle2 className="h-3 w-3" />
            <span>{t('feed.resolved')}</span>
          </span>
        )}
      </div>

      {/* Body text */}
      <div className="text-xs leading-relaxed text-slate-800 dark:text-slate-200 whitespace-pre-wrap">
        {renderBody(item.body || item.snippet)}
      </div>
    </div>
  );
}
