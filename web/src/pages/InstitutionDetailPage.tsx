import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Building2,
  Phone,
  MapPin,
  ArrowLeft,
  Edit3,
  Loader2,
  Trash2,
  Calendar,
  Users,
} from 'lucide-react';
import { apiFetch, type InstitutionResponse } from '../api/client';
import { InstitutionFormModal } from '../components/institutions/InstitutionFormModal';

interface InstitutionPersonItem {
  id: string;
  person_id: string;
  role?: string | null;
  department?: string | null;
  joined_year?: number | null;
  left_year?: number | null;
  is_current: boolean;
  person?: {
    id: string;
    full_name: string;
    occupation?: string | null;
    avatar_url?: string | null;
    thumb_url?: string | null;
    phones?: string[];
  } | null;
}

export function InstitutionDetailPage(): React.ReactElement {
  const { id } = useParams<{ id: string }>();
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [isEditModalOpen, setIsEditModalOpen] = useState(false);

  const {
    data: inst,
    isLoading,
    isError,
    refetch,
  } = useQuery<InstitutionResponse>({
    queryKey: ['institution', id],
    queryFn: () => apiFetch<InstitutionResponse>(`/api/v1/institutions/${id}`),
    enabled: !!id,
  });

  const { data: peopleData, refetch: refetchPeople } = useQuery<InstitutionPersonItem[]>({
    queryKey: ['institution-people', id],
    queryFn: () => apiFetch<InstitutionPersonItem[]>(`/api/v1/institutions/${id}/people`),
    enabled: !!id,
  });

  const removePersonMutation = useMutation({
    mutationFn: (personId: string) =>
      apiFetch(`/api/v1/institutions/${id}/people/${personId}`, {
        method: 'DELETE',
      }),
    onSuccess: () => {
      refetchPeople();
      queryClient.invalidateQueries({ queryKey: ['institution-people', id] });
    },
  });

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
      </div>
    );
  }

  if (isError || !inst) {
    return (
      <div className="rounded-3xl border border-red-200 bg-red-50 p-12 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
        <p className="font-semibold text-sm">প্রতিষ্ঠান খুঁজে পাওয়া যায়নি।</p>
        <button
          type="button"
          onClick={() => navigate('/institutions')}
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>তালিকায় ফিরে যান</span>
        </button>
      </div>
    );
  }

  const people = peopleData || [];
  const currentMembers = people.filter((p) => p.is_current);
  const formerMembers = people.filter((p) => !p.is_current);

  return (
    <div className="space-y-6">
      {/* Back button */}
      <div>
        <button
          type="button"
          onClick={() => navigate('/institutions')}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white transition"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>{t('institutions.title')}</span>
        </button>
      </div>

      {/* Header */}
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-950 sm:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <Building2 className="h-8 w-8" />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                  {inst.name}
                </h1>
                <span className="rounded-lg bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                  {inst.type}
                </span>
              </div>

              {inst.name_en && (
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {inst.name_en}
                </p>
              )}

              <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-slate-600 dark:text-slate-400">
                {inst.phone && (
                  <div className="flex items-center gap-1.5">
                    <Phone className="h-3.5 w-3.5 text-emerald-500" />
                    <span className="font-mono">{inst.phone}</span>
                  </div>
                )}
                {(inst.address_detail || inst.upazila_id) && (
                  <div className="flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5 text-blue-500" />
                    <span>{inst.address_detail || 'বাংলাদেশ'}</span>
                  </div>
                )}
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setIsEditModalOpen(true)}
            className="flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-900 transition self-start"
          >
            <Edit3 className="h-3.5 w-3.5" />
            <span>{t('common.edit')}</span>
          </button>
        </div>
      </div>

      {/* Linked People Sections */}
      <div className="space-y-6">
        <div className="flex items-center gap-2">
          <Users className="h-4 w-4 text-slate-400" />
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            যুক্ত ব্যক্তিবর্গ ({people.length})
          </h2>
        </div>

        {people.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-400 dark:border-slate-800 dark:bg-slate-950">
            এই প্রতিষ্ঠানে এখনও কোনো ব্যক্তি যুক্ত করা হয়নি।
          </div>
        ) : (
          <div className="space-y-6">
            {currentMembers.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">
                  {t('institutions.current_members')} ({currentMembers.length})
                </h3>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {currentMembers.map((item) => (
                    <PersonLinkCard
                      key={item.id}
                      item={item}
                      onRemove={() => removePersonMutation.mutate(item.person_id)}
                    />
                  ))}
                </div>
              </div>
            )}

            {formerMembers.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  {t('institutions.former_members')} ({formerMembers.length})
                </h3>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {formerMembers.map((item) => (
                    <PersonLinkCard
                      key={item.id}
                      item={item}
                      onRemove={() => removePersonMutation.mutate(item.person_id)}
                    />
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Edit Modal */}
      <InstitutionFormModal
        isOpen={isEditModalOpen}
        initialData={inst}
        onClose={() => setIsEditModalOpen(false)}
        onSuccess={() => refetch()}
      />
    </div>
  );
}

function PersonLinkCard({
  item,
  onRemove,
}: {
  item: InstitutionPersonItem;
  onRemove: () => void;
}): React.ReactElement {
  const p = item.person;
  return (
    <div className="flex items-start justify-between rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-950">
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-100 text-xs font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
          {p?.full_name.slice(0, 2).toUpperCase() || 'P'}
        </div>
        <div>
          <a
            href={`/persons/${item.person_id}`}
            className="text-xs font-bold text-slate-900 hover:text-blue-600 dark:text-white dark:hover:text-blue-400 transition"
          >
            {p?.full_name || 'ব্যক্তি'}
          </a>
          {item.role && (
            <p className="text-xs font-semibold text-slate-600 dark:text-slate-300 mt-0.5">
              {item.role} {item.department ? `(${item.department})` : ''}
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
          if (confirm('আপনি কি এই ব্যক্তিকে প্রতিষ্ঠান থেকে অপসরণ করতে চান?')) {
            onRemove();
          }
        }}
        className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition"
      >
        <Trash2 className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
