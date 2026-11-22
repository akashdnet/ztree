import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import {
  FolderTree,
  Plus,
  Loader2,
  ExternalLink,
  Users,
} from 'lucide-react';
import { apiFetch, type GroupResponse } from '../api/client';
import { GroupFormModal } from '../components/groups/GroupFormModal';

export function GroupsPage(): React.ReactElement {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [kindFilter, setKindFilter] = useState('');
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery<GroupResponse[]>({
    queryKey: ['groups', { kindFilter }],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (kindFilter) params.set('kind', kindFilter);
      params.set('root_only', 'true');
      return apiFetch<GroupResponse[]>(`/api/v1/groups?${params.toString()}`);
    },
  });

  const groups = data || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {t('groups.title')}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            পারিবারিক বংশানুক্রম, রাজনৈতিক বলয় ও বন্ধুমহল
          </p>
        </div>

        <button
          type="button"
          onClick={() => setIsCreateModalOpen(true)}
          className="flex items-center gap-1.5 rounded-xl bg-purple-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-purple-500/20 hover:bg-purple-700 transition"
        >
          <Plus className="h-4 w-4" />
          <span>{t('groups.add_group')}</span>
        </button>
      </div>

      {/* Kind Filter Tabs */}
      <div className="flex gap-2 border-b border-slate-200 dark:border-slate-800">
        {[
          { key: '', label: 'সকল গ্রুপ (All)' },
          { key: 'family', label: t('groups.kind_family') },
          { key: 'political_circle', label: t('groups.kind_political') },
          { key: 'friend_gang', label: t('groups.kind_friend_gang') },
          { key: 'other', label: t('groups.kind_other') },
        ].map((f) => (
          <button
            key={f.key}
            type="button"
            onClick={() => setKindFilter(f.key)}
            className={`border-b-2 px-3.5 py-2.5 text-xs font-bold transition whitespace-nowrap ${
              kindFilter === f.key
                ? 'border-purple-600 text-purple-600 dark:border-purple-400 dark:text-purple-400'
                : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {/* Grid */}
      {isLoading ? (
        <div className="flex h-64 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-purple-600" />
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          গ্রুপসমূহ লোড করতে ব্যর্থ হয়েছে
        </div>
      ) : groups.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-slate-200 bg-white p-12 text-center dark:border-slate-800 dark:bg-slate-950">
          <FolderTree className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-700" />
          <h3 className="mt-4 text-sm font-bold text-slate-900 dark:text-white">
            কোনো গ্রুপ পাওয়া যায়নি
          </h3>
          <button
            type="button"
            onClick={() => setIsCreateModalOpen(true)}
            className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-purple-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-purple-700 transition"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>নতুন গ্রুপ তৈরি করুন</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {groups.map((grp) => (
            <div
              key={grp.id}
              onClick={() => navigate(`/groups/${grp.id}`)}
              className="group flex cursor-pointer flex-col justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-sm hover:border-purple-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-950 dark:hover:border-purple-700/60 transition"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-purple-50 text-purple-600 dark:bg-purple-950 dark:text-purple-400">
                      <FolderTree className="h-6 w-6" />
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-slate-900 group-hover:text-purple-600 dark:text-white dark:group-hover:text-purple-400 transition">
                        {grp.name}
                      </h4>
                      <span className="rounded-md bg-purple-50 px-1.5 py-0.5 text-[10px] font-semibold text-purple-700 dark:bg-purple-950 dark:text-purple-300">
                        {grp.kind}
                      </span>
                    </div>
                  </div>
                  <ExternalLink className="h-4 w-4 text-slate-400 opacity-0 group-hover:opacity-100 transition" />
                </div>

                <div className="mt-4 flex items-center gap-3 text-xs text-slate-500 dark:text-slate-400">
                  <span className="flex items-center gap-1">
                    <Users className="h-3.5 w-3.5 text-slate-400" />
                    <span>সদস্যবৃন্দ</span>
                  </span>
                  <span>•</span>
                  <span>স্তর: {grp.depth ?? 0}</span>
                </div>
              </div>

              <div className="mt-4 border-t border-slate-100 dark:border-slate-800/80 pt-2.5 text-[10px] text-purple-600 dark:text-purple-400 font-semibold flex justify-end">
                <span>বৃক্ষ ও সদস্য দেখুন →</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Modal */}
      <GroupFormModal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        onSuccess={() => refetch()}
      />
    </div>
  );
}
