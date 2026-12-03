import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Layers,
  Loader2,
  UserCheck,
  X,
} from 'lucide-react';
import {
  apiFetch,
  type DuplicateCandidatePair,
  type MergeResponse,
} from '../../api/client';

interface MergeWizardModalProps {
  isOpen: boolean;
  pair: DuplicateCandidatePair | null;
  onClose: () => void;
  onMerged: () => void;
}

export function MergeWizardModal({
  isOpen,
  pair,
  onClose,
  onMerged,
}: MergeWizardModalProps): React.ReactElement | null {
  const { t } = useTranslation();
  const [primaryId, setPrimaryId] = useState<string>('');
  const [secondaryId, setSecondaryId] = useState<string>('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Initialize selected order when pair changes
  React.useEffect(() => {
    if (pair) {
      setPrimaryId(pair.person_a.id);
      setSecondaryId(pair.person_b.id);
      setErrorMsg(null);
    }
  }, [pair]);

  if (!isOpen || !pair) return null;

  const primary = pair.person_a.id === primaryId ? pair.person_a : pair.person_b;
  const secondary = pair.person_a.id === secondaryId ? pair.person_a : pair.person_b;

  const handleSwap = () => {
    const tmp = primaryId;
    setPrimaryId(secondaryId);
    setSecondaryId(tmp);
  };

  const handleConfirmMerge = async () => {
    if (!primaryId || !secondaryId || primaryId === secondaryId) return;
    setIsSubmitting(true);
    setErrorMsg(null);
    try {
      await apiFetch<MergeResponse>(`/api/v1/persons/${primaryId}/merge`, {
        method: 'POST',
        body: JSON.stringify({ secondary_id: secondaryId }),
      });
      onMerged();
      onClose();
    } catch (err: any) {
      setErrorMsg(err?.message || t('common.error'));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/60 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-2xl max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-6 shadow-2xl dark:border-slate-800 dark:bg-slate-900">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 pb-4 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-2xl bg-amber-500/10 text-amber-600 dark:bg-amber-500/20 dark:text-amber-400">
              <Layers className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                {t('intel.merge_button')}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t('intel.duplicate_desc')}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Warning banner */}
        <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-800 dark:border-amber-900/40 dark:bg-amber-950/30 dark:text-amber-300">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          <div>{t('intel.merge_warning')}</div>
        </div>

        {/* Reasons */}
        <div className="mt-3 flex flex-wrap gap-2">
          {pair.reasons.map((r) => (
            <span
              key={r.code}
              className="inline-flex items-center gap-1 rounded-lg bg-blue-50 px-2.5 py-1 text-[11px] font-semibold text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
            >
              <UserCheck className="h-3 w-3" />
              <span>{r.label}</span>
              {r.detail && <span className="opacity-70 font-normal">({r.detail})</span>}
            </span>
          ))}
          <span className="inline-flex items-center rounded-lg bg-slate-100 px-2.5 py-1 text-[11px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
            ম্যাচ স্কোর: {Math.round(pair.score * 100)}%
          </span>
        </div>

        {/* Comparison Cards */}
        <div className="mt-5 grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* Primary Profile Card */}
          <div className="rounded-2xl border-2 border-green-500/30 bg-green-50/20 p-4 dark:border-green-500/20 dark:bg-green-950/10">
            <div className="flex items-center justify-between">
              <span className="rounded-md bg-green-100 px-2 py-0.5 text-[10px] font-bold text-green-700 dark:bg-green-900/60 dark:text-green-300">
                {t('intel.primary_profile')}
              </span>
              <CheckCircle2 className="h-4 w-4 text-green-600 dark:text-green-400" />
            </div>
            <div className="mt-3">
              <h3 className="font-bold text-slate-900 dark:text-white">{primary.full_name}</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {primary.occupation || 'পেশা উল্লেখ নেই'}
              </p>
              <p className="mt-2 text-[10px] font-mono text-slate-400 break-all">ID: {primary.id}</p>
            </div>
          </div>

          {/* Secondary Profile Card */}
          <div className="rounded-2xl border-2 border-red-500/20 bg-red-50/20 p-4 dark:border-red-500/20 dark:bg-red-950/10">
            <div className="flex items-center justify-between">
              <span className="rounded-md bg-red-100 px-2 py-0.5 text-[10px] font-bold text-red-700 dark:bg-red-900/60 dark:text-red-300">
                {t('intel.secondary_profile')}
              </span>
              <X className="h-4 w-4 text-red-600 dark:text-red-400" />
            </div>
            <div className="mt-3">
              <h3 className="font-bold text-slate-900 dark:text-white">{secondary.full_name}</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {secondary.occupation || 'পেশা উল্লেখ নেই'}
              </p>
              <p className="mt-2 text-[10px] font-mono text-slate-400 break-all">ID: {secondary.id}</p>
            </div>
          </div>
        </div>

        {/* Swap button */}
        <div className="mt-3 flex justify-center">
          <button
            type="button"
            onClick={handleSwap}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-800 dark:text-slate-200"
          >
            <ArrowRight className="h-3.5 w-3.5" />
            <span>প্রাধান্য অদলবদল (Swap Keep/Delete)</span>
          </button>
        </div>

        {/* Error message */}
        {errorMsg && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
            {errorMsg}
          </div>
        )}

        {/* Actions */}
        <div className="mt-6 flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-800">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            disabled={isSubmitting}
            onClick={handleConfirmMerge}
            className="inline-flex items-center gap-1.5 rounded-xl bg-red-600 px-5 py-2 text-xs font-bold text-white shadow-sm hover:bg-red-700 disabled:opacity-50 transition"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>মার্জ হচ্ছে...</span>
              </>
            ) : (
              <span>{t('intel.merge_confirm')}</span>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
