import React, { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Building2,
  Plus,
  Loader2,
  Trash2,
  Calendar,
  Search,
  X,
  Save,
} from 'lucide-react';
import { apiFetch, type InstitutionResponse } from '../../api/client';

interface PersonInstitutionItem {
  id: string;
  institution_id: string;
  person_id: string;
  role?: string | null;
  designation?: string | null;
  institution_name?: string | null;
  department?: string | null;
  joined_year?: number | null;
  left_year?: number | null;
  is_current: boolean;
  institution?: {
    id: string;
    name: string;
    category?: string | null;
  } | null;
}

interface ProfileInstitutionsTabProps {
  personId: string;
}

export function ProfileInstitutionsTab({
  personId,
}: ProfileInstitutionsTabProps): React.ReactElement {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [isLinkModalOpen, setIsLinkModalOpen] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery<PersonInstitutionItem[]>({
    queryKey: ['person-institutions', personId],
    queryFn: () => apiFetch<PersonInstitutionItem[]>(`/api/v1/persons/${personId}/institutions`),
  });

  const links = data || [];
  const currentLinks = links.filter((l) => l.is_current);
  const formerLinks = links.filter((l) => !l.is_current);

  const deleteMutation = useMutation({
    mutationFn: (instId: string) =>
      apiFetch(`/api/v1/institutions/${instId}/people/${personId}`, {
        method: 'DELETE',
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['person-institutions', personId],
      });
    },
  });

  return (
    <div className="space-y-6">
      {/* Top action row */}
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white">
          {t('profile.institutions_tab')} ({links.length})
        </h3>
        <button
          type="button"
          onClick={() => setIsLinkModalOpen(true)}
          className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
        >
          <Plus className="h-4 w-4" />
          <span>{t('profile.link_institution')}</span>
        </button>
      </div>

      {isLoading ? (
        <div className="flex h-36 items-center justify-center">
          <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          প্রতিষ্ঠান তথ্য লোড করতে ব্যর্থ হয়েছে
        </div>
      ) : links.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
          কোনো প্রতিষ্ঠানে যুক্ত করা নেই। উপরের বাটনে ক্লিক করে প্রতিষ্ঠান যুক্ত করুন।
        </div>
      ) : (
        <div className="space-y-6">
          {/* Current */}
          {currentLinks.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                {t('institutions.current_members')} ({currentLinks.length})
              </h4>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {currentLinks.map((item) => (
                  <InstitutionLinkCard
                    key={item.id}
                    item={item}
                    onDelete={() => deleteMutation.mutate(item.institution_id)}
                  />
                ))}
              </div>
            </div>
          )}

          {/* Former */}
          {formerLinks.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                {t('institutions.former_members')} ({formerLinks.length})
              </h4>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {formerLinks.map((item) => (
                  <InstitutionLinkCard
                    key={item.id}
                    item={item}
                    onDelete={() => deleteMutation.mutate(item.institution_id)}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Link Institution Modal */}
      {isLinkModalOpen && (
        <LinkInstitutionModal
          isOpen={isLinkModalOpen}
          personId={personId}
          onClose={() => setIsLinkModalOpen(false)}
          onSuccess={() => refetch()}
        />
      )}
    </div>
  );
}

function InstitutionLinkCard({
  item,
  onDelete,
}: {
  item: PersonInstitutionItem;
  onDelete: () => void;
}): React.ReactElement {
  return (
    <div className="flex items-start justify-between rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-950">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
          <Building2 className="h-5 w-5" />
        </div>
        <div>
          <a
            href={`/institutions/${item.institution_id}`}
            className="text-xs font-bold text-slate-900 hover:text-blue-600 dark:text-white dark:hover:text-blue-400 transition"
          >
            {item.institution_name || item.institution?.name || 'প্রতিষ্ঠান'}
          </a>
          {(item.designation || item.role) && (
            <p className="text-xs font-semibold text-slate-600 dark:text-slate-300 mt-0.5">
              {item.designation || item.role} {item.department ? `(${item.department})` : ''}
            </p>
          )}
          {(item.joined_year || item.left_year) && (
            <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-400">
              <Calendar className="h-3 w-3" />
              <span>
                {item.joined_year || '...'} – {item.is_current ? 'বর্তমান' : item.left_year || '...'}
              </span>
            </p>
          )}
        </div>
      </div>

      <button
        type="button"
        onClick={() => {
          if (confirm('আপনি কি এই লিংকটি মুছে ফেলতে চান?')) {
            onDelete();
          }
        }}
        className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition"
      >
        <Trash2 className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}

function LinkInstitutionModal({
  isOpen,
  personId,
  onClose,
  onSuccess,
}: {
  isOpen: boolean;
  personId: string;
  onClose: () => void;
  onSuccess: () => void;
}): React.ReactElement | null {
  const { t } = useTranslation();
  const [instQuery, setInstQuery] = useState('');
  const [selectedInst, setSelectedInst] = useState<InstitutionResponse | null>(null);
  const [instCandidates, setInstCandidates] = useState<InstitutionResponse[]>([]);
  const [role, setRole] = useState('');
  const [department, setDepartment] = useState('');
  const [joinedYear, setJoinedYear] = useState('');
  const [leftYear, setLeftYear] = useState('');
  const [isCurrent, setIsCurrent] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!instQuery || instQuery.trim().length < 1 || selectedInst) {
      setInstCandidates([]);
      return;
    }

    let active = true;
    apiFetch<{ items: InstitutionResponse[] }>(
      `/api/v1/institutions?q=${encodeURIComponent(instQuery)}&limit=5`
    )
      .then((res) => {
        if (active) setInstCandidates(res.items || []);
      })
      .catch(() => {
        if (active) setInstCandidates([]);
      });

    return () => {
      active = false;
    };
  }, [instQuery, selectedInst]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedInst) {
      setError('প্রতিষ্ঠান নির্বাচন করুন');
      return;
    }

    setError(null);
    setIsSubmitting(true);

    try {
      await apiFetch(`/api/v1/institutions/${selectedInst.id}/people`, {
        method: 'POST',
        body: JSON.stringify({
          person_id: personId,
          role: role.trim() || null,
          department: department.trim() || null,
          joined_year: joinedYear ? parseInt(joinedYear, 10) : null,
          left_year: leftYear && !isCurrent ? parseInt(leftYear, 10) : null,
          is_current: isCurrent,
        }),
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.message || 'সংরক্ষণ ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-lg max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">
            {t('profile.link_institution')}
          </h3>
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
              প্রতিষ্ঠান খুঁজুন *
            </label>
            {selectedInst ? (
              <div className="flex items-center justify-between rounded-xl border border-blue-200 bg-blue-50/60 p-2.5 dark:border-blue-900/50 dark:bg-blue-950/30">
                <span className="text-xs font-bold text-slate-900 dark:text-white">
                  {selectedInst.name}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedInst(null);
                    setInstQuery('');
                  }}
                  className="rounded-lg p-1 text-slate-400 hover:bg-blue-100 text-xs"
                >
                  পরিবর্তন
                </button>
              </div>
            ) : (
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={instQuery}
                  onChange={(e) => setInstQuery(e.target.value)}
                  placeholder="প্রতিষ্ঠানের নাম লিখুন..."
                  className="block w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />

                {instCandidates.length > 0 && (
                  <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-48 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
                    {instCandidates.map((inst) => (
                      <button
                        key={inst.id}
                        type="button"
                        onClick={() => {
                          setSelectedInst(inst);
                          setInstCandidates([]);
                        }}
                        className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-blue-50 dark:hover:bg-blue-950/60 transition"
                      >
                        <span className="font-semibold text-slate-900 dark:text-white">
                          {inst.name}
                        </span>
                        <span className="text-[10px] text-slate-400">
                          {inst.type}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('institutions.role')}
              </label>
              <input
                type="text"
                value={role}
                onChange={(e) => setRole(e.target.value)}
                placeholder="ম্যানেজার, শিক্ষক, সদস্য..."
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('institutions.department')}
              </label>
              <input
                type="text"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="শাখা / বিভাগ"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                যোগদানের সাল
              </label>
              <input
                type="number"
                min={1950}
                max={2050}
                value={joinedYear}
                onChange={(e) => setJoinedYear(e.target.value)}
                placeholder="2020"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                ছাড়ার সাল
              </label>
              <input
                type="number"
                min={1950}
                max={2050}
                disabled={isCurrent}
                value={leftYear}
                onChange={(e) => setLeftYear(e.target.value)}
                placeholder="2023"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div className="flex items-center gap-2">
            <input
              type="checkbox"
              id="isCurrentCheckbox"
              checked={isCurrent}
              onChange={(e) => setIsCurrent(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500 dark:border-slate-700 dark:bg-slate-900"
            />
            <label
              htmlFor="isCurrentCheckbox"
              className="text-xs font-medium text-slate-700 dark:text-slate-300 cursor-pointer"
            >
              বর্তমানে কর্মরত / সদস্য
            </label>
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
