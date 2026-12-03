import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X, ArrowRightLeft, Loader2, Save } from 'lucide-react';
import { apiFetch, type GroupResponse } from '../../api/client';

interface GroupMemberMoveModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  currentGroupId: string;
  personId: string;
  personName: string;
  availableGroups: GroupResponse[];
}

export function GroupMemberMoveModal({
  isOpen,
  onClose,
  onSuccess,
  currentGroupId,
  personId,
  personName,
  availableGroups,
}: GroupMemberMoveModalProps): React.ReactElement | null {
  const { t } = useTranslation();

  const [toGroupId, setToGroupId] = useState(
    availableGroups.find((g) => g.id !== currentGroupId)?.id || ''
  );
  const [roleLabel, setRoleLabel] = useState('');
  const [note, setNote] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!toGroupId) {
      setError('গন্তব্য গ্রুপ নির্বাচন করুন');
      return;
    }

    setError(null);
    setIsSubmitting(true);

    try {
      await apiFetch(`/api/v1/groups/${currentGroupId}/members/${personId}/move`, {
        method: 'POST',
        body: JSON.stringify({
          to_group_id: toGroupId,
          role_label: roleLabel.trim() || null,
          note: note.trim() || null,
        }),
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.message || 'সদস্য স্থানান্তর করতে ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-md max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-amber-100 text-amber-600 dark:bg-amber-950 dark:text-amber-400">
              <ArrowRightLeft className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {t('groups.move_member')}
              </h3>
              <p className="text-xs text-slate-500">
                {personName} কে অন্য উপ-গ্রুপে স্থানান্তর
              </p>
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
              গন্তব্য গ্রুপ (Target Sub-group) *
            </label>
            <select
              value={toGroupId}
              onChange={(e) => setToGroupId(e.target.value)}
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              {availableGroups
                .filter((g) => g.id !== currentGroupId)
                .map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name} (স্তর: {g.depth ?? 0})
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              নতুন ভূমিকা / পদবী (ঐচ্ছিক)
            </label>
            <input
              type="text"
              value={roleLabel}
              onChange={(e) => setRoleLabel(e.target.value)}
              placeholder="যেমন: জ্যেষ্ঠ সদস্য"
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              নোট
            </label>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="স্থানান্তরের কারণ বা বিবরণ..."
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
              className="flex items-center gap-1.5 rounded-xl bg-amber-600 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-amber-500/20 hover:bg-amber-700 focus:outline-none focus:ring-2 focus:ring-amber-500/30 disabled:opacity-50 transition"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>স্থানান্তর হচ্ছে...</span>
                </>
              ) : (
                <>
                  <Save className="h-3.5 w-3.5" />
                  <span>স্থানান্তর নিশ্চিত করুন</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
