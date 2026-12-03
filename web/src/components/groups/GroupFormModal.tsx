import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X, FolderTree, Loader2, Save } from 'lucide-react';
import { apiFetch, type GroupResponse } from '../../api/client';

interface GroupFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (grp: GroupResponse) => void;
  parentGroupId?: string | null;
  defaultKind?: 'family' | 'political_circle' | 'friend_gang' | 'other';
}

export function GroupFormModal({
  isOpen,
  onClose,
  onSuccess,
  parentGroupId,
  defaultKind = 'family',
}: GroupFormModalProps): React.ReactElement | null {
  const { t } = useTranslation();

  const [name, setName] = useState('');
  const [kind, setKind] = useState<'family' | 'political_circle' | 'friend_gang' | 'other'>(defaultKind);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;

    setError(null);
    setIsSubmitting(true);

    try {
      const res = await apiFetch<GroupResponse>('/api/v1/groups', {
        method: 'POST',
        body: JSON.stringify({
          name: name.trim(),
          kind,
          parent_group_id: parentGroupId || null,
        }),
      });
      onSuccess(res);
      onClose();
    } catch (err: any) {
      setError(err.message || 'গ্রুপ তৈরি করতে ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-md max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-purple-100 text-purple-600 dark:bg-purple-950 dark:text-purple-400">
              <FolderTree className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {parentGroupId ? 'উপ-গ্রুপ তৈরি করুন' : t('groups.add_group')}
              </h3>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              গ্রুপের নাম *
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="যেমন: ঢাকার নবাব পরিবার, বন্ধু মহল..."
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              গ্রুপের ধরন (Kind)
            </label>
            <select
              value={kind}
              disabled={!!parentGroupId}
              onChange={(e) => setKind(e.target.value as any)}
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              <option value="family">{t('groups.kind_family')}</option>
              <option value="political_circle">{t('groups.kind_political')}</option>
              <option value="friend_gang">{t('groups.kind_friend_gang')}</option>
              <option value="other">{t('groups.kind_other')}</option>
            </select>
          </div>

          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 transition"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-blue-500/20 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500/30 disabled:opacity-50 transition"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>তৈরি হচ্ছে...</span>
                </>
              ) : (
                <>
                  <Save className="h-3.5 w-3.5" />
                  <span>{t('common.save')}</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
