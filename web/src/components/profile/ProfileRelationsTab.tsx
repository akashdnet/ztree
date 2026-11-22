import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Plus,
  Users,
  Briefcase,
  Flame,
  Shield,
  Heart,
  Trash2,
  Loader2,
  Calendar,
  AlertTriangle,
} from 'lucide-react';
import { apiFetch, type RelationshipResponse } from '../../api/client';
import { AddRelationshipModal } from './AddRelationshipModal';

interface ProfileRelationsTabProps {
  personId: string;
}

export function ProfileRelationsTab({
  personId,
}: ProfileRelationsTabProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const isBn = !i18n.language.startsWith('en');
  const queryClient = useQueryClient();
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery<{
    [category: string]: RelationshipResponse[];
  }>({
    queryKey: ['person-relationships', personId],
    queryFn: () =>
      apiFetch<{ [category: string]: RelationshipResponse[] }>(
        `/api/v1/persons/${personId}/relationships?grouped=true`
      ),
  });

  const deleteMutation = useMutation({
    mutationFn: (relId: string) =>
      apiFetch(`/api/v1/relationships/${relId}`, { method: 'DELETE' }),
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: ['person-relationships', personId],
      });
    },
  });

  const categories = [
    { key: 'family', label: t('relationships.cat_family'), icon: Heart, color: 'text-purple-600 bg-purple-50 dark:bg-purple-950/40' },
    { key: 'social', label: t('relationships.cat_social'), icon: Users, color: 'text-blue-600 bg-blue-50 dark:bg-blue-950/40' },
    { key: 'power', label: t('relationships.cat_power'), icon: Shield, color: 'text-amber-600 bg-amber-50 dark:bg-amber-950/40' },
    { key: 'business', label: t('relationships.cat_business'), icon: Briefcase, color: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/40' },
    { key: 'conflict', label: t('relationships.cat_conflict'), icon: Flame, color: 'text-red-600 bg-red-50 dark:bg-red-950/40' },
  ];

  const grouped = data || {};
  const totalRels = Object.values(grouped).reduce((acc, list) => acc + (list?.length || 0), 0);

  return (
    <div className="space-y-6">
      {/* Top action row */}
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white">
          {t('relationships.title')} ({totalRels})
        </h3>
        <button
          type="button"
          onClick={() => setIsAddModalOpen(true)}
          className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
        >
          <Plus className="h-4 w-4" />
          <span>{t('relationships.add')}</span>
        </button>
      </div>

      {isLoading ? (
        <div className="flex h-36 items-center justify-center">
          <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          সম্পর্কসমূহ লোড করতে ব্যর্থ হয়েছে
        </div>
      ) : totalRels === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
          কোনো সম্পর্ক পাওয়া যায়নি। উপরের বাটনে ক্লিক করে নতুন সম্পর্ক যুক্ত করুন।
        </div>
      ) : (
        <div className="space-y-6">
          {categories.map((cat) => {
            const rels = grouped[cat.key] || [];
            if (rels.length === 0) return null;

            const Icon = cat.icon;

            return (
              <div key={cat.key} className="space-y-3">
                <div className="flex items-center gap-2">
                  <div className={`p-1.5 rounded-lg ${cat.color}`}>
                    <Icon className="h-4 w-4" />
                  </div>
                  <h4 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider">
                    {cat.label} ({rels.length})
                  </h4>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {rels.map((rel) => {
                    const other = rel.other_person;
                    const roleLabel = isBn
                      ? rel.my_role_label_bn || rel.my_role
                      : rel.my_role_label_en || rel.my_role;

                    return (
                      <div
                        key={rel.id}
                        className={`rounded-2xl border p-4 transition ${
                          rel.status === 'strained'
                            ? 'border-amber-300 bg-amber-50/20 dark:border-amber-900/40 dark:bg-amber-950/10'
                            : rel.status === 'ended'
                            ? 'border-slate-200 bg-slate-50 opacity-60 dark:border-slate-800 dark:bg-slate-900/20'
                            : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-3">
                          <div className="flex items-start gap-3 min-w-0">
                            {/* Avatar */}
                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-100 text-xs font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                              {other?.full_name.slice(0, 2).toUpperCase() || 'P'}
                            </div>

                            <div className="min-w-0">
                              <a
                                href={`/persons/${other?.id}`}
                                className="text-xs font-bold text-slate-900 hover:text-blue-600 dark:text-white dark:hover:text-blue-400 transition truncate block"
                              >
                                {other?.full_name}
                              </a>

                              {/* Role label & custom label */}
                              <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                                <span className="font-semibold text-blue-600 dark:text-blue-400">
                                  {roleLabel}
                                </span>
                                {rel.custom_label && (
                                  <span className="text-slate-500">
                                    ({rel.custom_label})
                                  </span>
                                )}
                              </div>
                            </div>
                          </div>

                          {/* Delete action */}
                          <button
                            type="button"
                            onClick={() => {
                              if (confirm('আপনি কি এই সম্পর্কটি মুছে ফেলতে চান?')) {
                                deleteMutation.mutate(rel.id);
                              }
                            }}
                            className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>

                        {/* Strength & Status */}
                        <div className="mt-3 flex items-center justify-between border-t border-slate-100 dark:border-slate-800/80 pt-2.5 text-[10px]">
                          <div className="flex items-center gap-1.5">
                            <span className="text-slate-400">গভীরতা:</span>
                            <div className="flex gap-0.5">
                              {[1, 2, 3, 4, 5].map((s) => (
                                <span
                                  key={s}
                                  className={`h-1.5 w-1.5 rounded-full ${
                                    s <= rel.strength
                                      ? 'bg-blue-600'
                                      : 'bg-slate-200 dark:bg-slate-700'
                                  }`}
                                />
                              ))}
                            </div>
                          </div>

                          <div className="flex items-center gap-1.5">
                            {rel.status === 'strained' && (
                              <span className="inline-flex items-center gap-0.5 rounded-md bg-amber-100 px-1.5 py-0.5 font-bold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                                <AlertTriangle className="h-2.5 w-2.5" />
                                {t('relationships.strained')}
                              </span>
                            )}
                            {rel.status === 'ended' && (
                              <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                                {t('relationships.ended')}
                              </span>
                            )}
                            {rel.status === 'active' && (
                              <span className="rounded-md bg-emerald-100 px-1.5 py-0.5 font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                                {t('relationships.active')}
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Since / Note */}
                        {(rel.since_year || rel.note) && (
                          <div className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
                            {rel.since_year && (
                              <span className="inline-flex items-center gap-1 mr-2 text-[10px]">
                                <Calendar className="h-2.5 w-2.5" />
                                শুরু: {rel.since_year}
                              </span>
                            )}
                            {rel.note && <p className="mt-0.5 italic text-slate-600 dark:text-slate-300">{rel.note}</p>}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Add Relationship Modal */}
      <AddRelationshipModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        onSuccess={() => refetch()}
        personId={personId}
      />
    </div>
  );
}
