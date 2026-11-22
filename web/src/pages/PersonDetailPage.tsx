import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  FileText,
  Network,
  Building2,
  FolderTree,
  Sparkles,
  ArrowLeft,
  Loader2,
  Activity,
  Shield,
} from 'lucide-react';
import { apiFetch, type PersonResponse } from '../api/client';
import { ProfileHeader } from '../components/profile/ProfileHeader';
import { ProfileNotesTab } from '../components/profile/ProfileNotesTab';
import { ProfileRelationsTab } from '../components/profile/ProfileRelationsTab';
import { ProfileInstitutionsTab } from '../components/profile/ProfileInstitutionsTab';
import { ProfileGroupsTab } from '../components/profile/ProfileGroupsTab';
import { ProfileSuggestionsTab } from '../components/profile/ProfileSuggestionsTab';
import { ProfileInsightsTab } from '../components/profile/ProfileInsightsTab';
import { ProfileDossierTab } from '../components/profile/ProfileDossierTab';
import { PersonFormModal } from '../components/persons/PersonFormModal';

export function PersonDetailPage(): React.ReactElement {
  const { id } = useParams<{ id: string }>();
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState<
    'notes' | 'relations' | 'institutions' | 'groups' | 'suggestions' | 'insights' | 'dossier'
  >('notes');
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);

  const {
    data: person,
    isLoading,
    isError,
    refetch,
  } = useQuery<PersonResponse>({
    queryKey: ['person', id],
    queryFn: () => apiFetch<PersonResponse>(`/api/v1/persons/${id}`),
    enabled: !!id,
  });

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="flex flex-col items-center gap-2 text-slate-400">
          <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
          <span className="text-xs">{t('common.loading')}</span>
        </div>
      </div>
    );
  }

  if (isError || !person) {
    return (
      <div className="rounded-3xl border border-red-200 bg-red-50 p-12 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
        <p className="font-semibold text-sm">ব্যক্তি খুঁজে পাওয়া যায়নি।</p>
        <button
          type="button"
          onClick={() => navigate('/persons')}
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>তালিকায় ফিরে যান</span>
        </button>
      </div>
    );
  }

  const tabs = [
    { key: 'notes', label: t('profile.notes_tab'), icon: FileText },
    { key: 'relations', label: t('profile.relations_tab'), icon: Network },
    { key: 'institutions', label: t('profile.institutions_tab'), icon: Building2 },
    { key: 'groups', label: t('profile.groups_tab'), icon: FolderTree },
    { key: 'suggestions', label: t('profile.suggestions_tab', 'পরামর্শ ও পূর্বাভাস'), icon: Sparkles },
    { key: 'insights', label: t('profile.insights_tab', 'আচরণ বিশ্লেষণ'), icon: Activity },
    { key: 'dossier', label: t('profile.dossier_tab', 'ডোসিয়ার'), icon: Shield },
  ];

  return (
    <div className="space-y-6">
      {/* Back button */}
      <div>
        <button
          type="button"
          onClick={() => navigate('/persons')}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white transition"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>{t('persons.title')}</span>
        </button>
      </div>

      {/* Profile Header */}
      <ProfileHeader
        person={person}
        onEdit={() => setIsEditModalOpen(true)}
        onReload={() => refetch()}
      />

      {/* Tab Navigation */}
      <div className="flex border-b border-slate-200 dark:border-slate-800 gap-1 overflow-x-auto">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              onClick={() => setActiveTab(tab.key as any)}
              className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition whitespace-nowrap ${
                isActive
                  ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
                  : 'border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700 dark:text-slate-400 dark:hover:border-slate-700 dark:hover:text-slate-200'
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      <div className="pt-2">
        {activeTab === 'notes' && <ProfileNotesTab personId={person.id} />}
        {activeTab === 'relations' && <ProfileRelationsTab personId={person.id} />}
        {activeTab === 'institutions' && <ProfileInstitutionsTab personId={person.id} />}
        {activeTab === 'groups' && <ProfileGroupsTab personId={person.id} />}
        {activeTab === 'suggestions' && <ProfileSuggestionsTab personId={person.id} />}
        {activeTab === 'insights' && <ProfileInsightsTab personId={person.id} />}
        {activeTab === 'dossier' && <ProfileDossierTab personId={person.id} />}
      </div>

      {/* Edit Person Modal */}
      <PersonFormModal
        isOpen={isEditModalOpen}
        initialData={person}
        onClose={() => setIsEditModalOpen(false)}
        onSuccess={() => refetch()}
      />
    </div>
  );
}
