import React, { useState, useEffect, useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import { useQuery } from '@tanstack/react-query';
import { X, Network, Loader2, Save, Search, User } from 'lucide-react';
import {
  apiFetch,
  type RelationTypeItem,
  type RelationshipResponse,
  type PersonResponse,
} from '../../api/client';

interface AddRelationshipModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (rel: RelationshipResponse) => void;
  personId: string;
  initialTarget?: PersonResponse | null;
  initialCategory?: 'family' | 'social' | 'power' | 'business' | 'conflict';
  initialTypeCode?: string;
  initialCustomLabel?: string;
}

export function AddRelationshipModal({
  isOpen,
  onClose,
  onSuccess,
  personId,
  initialTarget,
  initialCategory,
  initialTypeCode,
  initialCustomLabel,
}: AddRelationshipModalProps): React.ReactElement | null {
  const { t, i18n } = useTranslation();
  const isBn = !i18n.language.startsWith('en');

  const [targetQuery, setTargetQuery] = useState('');
  const [selectedTarget, setSelectedTarget] = useState<PersonResponse | null>(null);
  const [targetCandidates, setTargetCandidates] = useState<PersonResponse[]>([]);
  const [isSearchingTarget, setIsSearchingTarget] = useState(false);

  const [category, setCategory] = useState<
    'family' | 'social' | 'power' | 'business' | 'conflict'
  >(initialCategory || 'social');
  const [typeCode, setTypeCode] = useState<string>(initialTypeCode || '');
  const [strength, setStrength] = useState<number>(3);
  const [status, setStatus] = useState<string>('active');
  const [customLabel, setCustomLabel] = useState<string>('');
  const [reverseCustomLabel, setReverseCustomLabel] = useState<string>('');
  const [sinceYear, setSinceYear] = useState<string>('');
  const [note, setNote] = useState<string>('');

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Fetch relation types catalog
  const { data: catalogData } = useQuery<{ types: RelationTypeItem[] }>({
    queryKey: ['relation-types-catalog'],
    queryFn: () => apiFetch<{ types: RelationTypeItem[] }>('/api/v1/relation-types'),
    staleTime: 1000 * 60 * 60 * 24,
  });

  const allTypes: RelationTypeItem[] = catalogData?.types || [];

  const filteredTypes = useMemo(() => {
    return allTypes.filter((t) => t.category === category);
  }, [allTypes, category]);

  // Set default typeCode when category changes
  useEffect(() => {
    if (filteredTypes.length > 0) {
      const exists = filteredTypes.some((t) => t.id === typeCode);
      if (!exists) {
        setTypeCode(filteredTypes[0].id);
        setStrength(filteredTypes[0].default_strength || 3);
      }
    }
  }, [filteredTypes, typeCode]);

  useEffect(() => {
    if (isOpen) {
      setTargetQuery(initialTarget?.full_name || '');
      setSelectedTarget(initialTarget || null);
      setTargetCandidates([]);
      if (initialCategory) {
        setCategory(initialCategory);
      }
      if (initialTypeCode) {
        setTypeCode(initialTypeCode);
      }
      setStrength(3);
      setStatus('active');
      setCustomLabel(initialCustomLabel || '');
      setReverseCustomLabel('');
      setSinceYear('');
      setNote('');
      setError(null);
    }
  }, [isOpen, initialTarget, initialCategory, initialTypeCode, initialCustomLabel]);

  // Target person search
  useEffect(() => {
    if (!targetQuery || targetQuery.trim().length < 1 || selectedTarget) {
      setTargetCandidates([]);
      return;
    }

    let active = true;
    setIsSearchingTarget(true);

    apiFetch<{ items: PersonResponse[] }>(
      `/api/v1/persons?q=${encodeURIComponent(targetQuery)}&limit=5`
    )
      .then((res) => {
        if (active) {
          const filtered = (res.items || []).filter((p) => p.id !== personId);
          setTargetCandidates(filtered);
        }
      })
      .catch(() => {
        if (active) setTargetCandidates([]);
      })
      .finally(() => {
        if (active) setIsSearchingTarget(false);
      });

    return () => {
      active = false;
    };
  }, [targetQuery, personId, selectedTarget]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTarget) {
      setError('দয়া করে অপর ব্যক্তিকে নির্বাচন করুন');
      return;
    }
    if (!typeCode) {
      setError('সম্পর্কের ধরন নির্বাচন করুন');
      return;
    }

    setError(null);
    setIsSubmitting(true);

    try {
      const res = await apiFetch<RelationshipResponse>('/api/v1/relationships', {
        method: 'POST',
        body: JSON.stringify({
          person_a_id: personId,
          person_b_id: selectedTarget.id,
          type_code: typeCode,
          strength,
          status,
          custom_label: customLabel.trim() || null,
          reverse_custom_label: reverseCustomLabel.trim() || null,
          since_year: sinceYear ? parseInt(sinceYear, 10) : null,
          note: note.trim() || null,
        }),
      });

      onSuccess(res);
      onClose();
    } catch (err: any) {
      setError(err.message || 'সম্পর্ক সংরক্ষণ করতে ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-xl max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-400">
              <Network className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {t('relationships.add')}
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
          {/* Target Person Picker */}
          <div className="relative">
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              অপর ব্যক্তি (Target Person) *
            </label>
            {selectedTarget ? (
              <div className="flex items-center justify-between rounded-xl border border-blue-200 bg-blue-50/60 p-2.5 dark:border-blue-900/50 dark:bg-blue-950/30">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-xs font-bold text-white">
                    {selectedTarget.full_name.slice(0, 2).toUpperCase()}
                  </div>
                  <div>
                    <div className="text-xs font-bold text-slate-900 dark:text-white">
                      {selectedTarget.full_name}
                    </div>
                    {selectedTarget.occupation && (
                      <div className="text-[10px] text-slate-500">
                        {selectedTarget.occupation}
                      </div>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedTarget(null);
                    setTargetQuery('');
                  }}
                  className="rounded-lg p-1 text-slate-400 hover:bg-blue-100 dark:hover:bg-blue-900 text-xs"
                >
                  পরিবর্তন
                </button>
              </div>
            ) : (
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={targetQuery}
                  onChange={(e) => setTargetQuery(e.target.value)}
                  placeholder="নাম অথবা ফোন দিয়ে ব্যক্তি খুঁজুন..."
                  className="block w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                {isSearchingTarget && (
                  <div className="absolute right-3 top-2.5">
                    <Loader2 className="h-4 w-4 animate-spin text-slate-400" />
                  </div>
                )}

                {targetCandidates.length > 0 && (
                  <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-48 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
                    {targetCandidates.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => {
                          setSelectedTarget(p);
                          setTargetQuery('');
                          setTargetCandidates([]);
                        }}
                        className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-blue-50 dark:hover:bg-blue-950/60 transition"
                      >
                        <div className="flex items-center gap-2">
                          <User className="h-3.5 w-3.5 text-slate-400" />
                          <span className="font-semibold text-slate-900 dark:text-white">
                            {p.full_name}
                          </span>
                        </div>
                        {p.occupation && (
                          <span className="text-[10px] text-slate-400">
                            {p.occupation}
                          </span>
                        )}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Category & Relation Type */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('relationships.category')}
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as any)}
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                <option value="family">{t('relationships.cat_family')}</option>
                <option value="social">{t('relationships.cat_social')}</option>
                <option value="power">{t('relationships.cat_power')}</option>
                <option value="business">{t('relationships.cat_business')}</option>
                <option value="conflict">{t('relationships.cat_conflict')}</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('relationships.type')}
              </label>
              <select
                value={typeCode}
                onChange={(e) => {
                  setTypeCode(e.target.value);
                  const found = allTypes.find((t) => t.id === e.target.value);
                  if (found) setStrength(found.default_strength || 3);
                }}
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                {filteredTypes.map((t) => (
                  <option key={t.id} value={t.id}>
                    {isBn ? `${t.label_bn} (${t.label_en})` : `${t.label_en} (${t.label_bn})`}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Strength Slider & Status */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300">
                  {t('relationships.strength')}: {strength}/5
                </label>
                <div className="flex gap-1">
                  {[1, 2, 3, 4, 5].map((s) => (
                    <span
                      key={s}
                      className={`h-2 w-2 rounded-full ${
                        s <= strength ? 'bg-blue-600' : 'bg-slate-200 dark:bg-slate-700'
                      }`}
                    />
                  ))}
                </div>
              </div>
              <input
                type="range"
                min={1}
                max={5}
                value={strength}
                onChange={(e) => setStrength(parseInt(e.target.value, 10))}
                className="w-full accent-blue-600"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('relationships.status')}
              </label>
              <select
                value={status}
                onChange={(e) => setStatus(e.target.value)}
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                <option value="active">{t('relationships.active')} (সক্রিয়)</option>
                <option value="strained">{t('relationships.strained')} (টানাপোড়েন)</option>
                <option value="ended">{t('relationships.ended')} (বিচ্ছিন্ন)</option>
              </select>
            </div>
          </div>

          {/* Custom Labels & Since */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                আমার দিক থেকে পদবী
              </label>
              <input
                type="text"
                value={customLabel}
                onChange={(e) => setCustomLabel(e.target.value)}
                placeholder="যেমন: বড় মামা"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                অপরের দিক থেকে পদবী
              </label>
              <input
                type="text"
                value={reverseCustomLabel}
                onChange={(e) => setReverseCustomLabel(e.target.value)}
                placeholder="যেমন: ভাগ্নে"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                শুরুর সাল (Since Year)
              </label>
              <input
                type="number"
                min={1950}
                max={2050}
                value={sinceYear}
                onChange={(e) => setSinceYear(e.target.value)}
                placeholder="2018"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>
          </div>

          {/* Notes */}
          <div>
            <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
              {t('relationships.notes')}
            </label>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="সম্পর্ক সম্পর্কিত কোনো বিশেষ তথ্য..."
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          {/* Actions */}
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
