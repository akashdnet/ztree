import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { X, Link2, Loader2, Save, Search } from 'lucide-react';
import { apiFetch, type GroupResponse } from '../../api/client';

interface GroupLinkModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  currentGroupId: string;
}

export function GroupLinkModal({
  isOpen,
  onClose,
  onSuccess,
  currentGroupId,
}: GroupLinkModalProps): React.ReactElement | null {
  const { t } = useTranslation();

  const [toGroupQuery, setToGroupQuery] = useState('');
  const [selectedToGroup, setSelectedToGroup] = useState<GroupResponse | null>(null);
  const [groupCandidates, setGroupCandidates] = useState<GroupResponse[]>([]);
  const [isSearching, setIsSearching] = useState(false);

  const [linkType, setLinkType] = useState<
    'in_laws' | 'maternal' | 'paternal_branch' | 'branch' | 'other'
  >('in_laws');
  const [note, setNote] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!toGroupQuery || toGroupQuery.trim().length < 1 || selectedToGroup) {
      setGroupCandidates([]);
      return;
    }

    let active = true;
    setIsSearching(true);

    apiFetch<GroupResponse[]>('/api/v1/groups')
      .then((res) => {
        if (active) {
          const q = toGroupQuery.toLowerCase();
          const filtered = (res || []).filter(
            (g) => g.id !== currentGroupId && g.name.toLowerCase().includes(q)
          );
          setGroupCandidates(filtered);
        }
      })
      .catch(() => {
        if (active) setGroupCandidates([]);
      })
      .finally(() => {
        if (active) setIsSearching(false);
      });

    return () => {
      active = false;
    };
  }, [toGroupQuery, currentGroupId, selectedToGroup]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedToGroup) {
      setError('অপর গ্রুপ নির্বাচন করুন');
      return;
    }

    setError(null);
    setIsSubmitting(true);

    try {
      await apiFetch('/api/v1/group-links', {
        method: 'POST',
        body: JSON.stringify({
          from_group_id: currentGroupId,
          to_group_id: selectedToGroup.id,
          link_type: linkType,
          note: note.trim() || null,
        }),
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.message || 'গ্রুপ লিংক তৈরি করতে ব্যর্থ হয়েছে');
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
              <Link2 className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {t('groups.add_link')}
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
          <div className="relative">
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              যুক্ত করার গ্রুপ খুঁজুন *
            </label>
            {selectedToGroup ? (
              <div className="flex items-center justify-between rounded-xl border border-purple-200 bg-purple-50/60 p-2.5 dark:border-purple-900/50 dark:bg-purple-950/30">
                <span className="text-xs font-bold text-purple-900 dark:text-purple-300">
                  {selectedToGroup.name}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedToGroup(null);
                    setToGroupQuery('');
                  }}
                  className="rounded-lg p-1 text-slate-400 hover:bg-purple-100 text-xs"
                >
                  পরিবর্তন
                </button>
              </div>
            ) : (
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={toGroupQuery}
                  onChange={(e) => setToGroupQuery(e.target.value)}
                  placeholder="গ্রুপের নাম লিখুন..."
                  className="block w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />

                {isSearching && (
                  <div className="absolute right-3 top-2.5">
                    <Loader2 className="h-4 w-4 animate-spin text-slate-400" />
                  </div>
                )}

                {groupCandidates.length > 0 && (
                  <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-48 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
                    {groupCandidates.map((grp) => (
                      <button
                        key={grp.id}
                        type="button"
                        onClick={() => {
                          setSelectedToGroup(grp);
                          setGroupCandidates([]);
                        }}
                        className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-purple-50 dark:hover:bg-purple-950/60 transition"
                      >
                        <span className="font-semibold text-slate-900 dark:text-white">
                          {grp.name}
                        </span>
                        <span className="text-[10px] text-slate-400">
                          {grp.kind}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              সম্পর্কের ধরন (Link Type)
            </label>
            <select
              value={linkType}
              onChange={(e) => setLinkType(e.target.value as any)}
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              <option value="in_laws">শ্বশুরবাড়ি (In-laws / Affinal)</option>
              <option value="maternal">মামাবাড়ি (Maternal Kin)</option>
              <option value="paternal_branch">বংশের শাখা (Paternal Branch)</option>
              <option value="branch">শাখা (Branch)</option>
              <option value="other">অন্যান্য (Other)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              নোট
            </label>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="যোগসূত্র সংক্রান্ত কোনো তথ্য..."
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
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
              className="flex items-center gap-1.5 rounded-xl bg-purple-600 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-purple-500/20 hover:bg-purple-700 focus:outline-none focus:ring-2 focus:ring-purple-500/30 disabled:opacity-50 transition"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>সংরক্ষণ হচ্ছে...</span>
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
