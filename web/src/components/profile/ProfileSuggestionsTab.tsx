import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Sparkles,
  Heart,
  Network,
  FolderTree,
  Loader2,
  RefreshCw,
  CheckCircle2,
} from 'lucide-react';
import {
  apiFetch,
  type SuggestionEnvelope,
  type SuggestionListResponse,
  type PersonResponse,
} from '../../api/client';
import { SuggestionCard } from '../suggestions/SuggestionCard';
import { AddRelationshipModal } from './AddRelationshipModal';

interface ProfileSuggestionsTabProps {
  personId: string;
}

export function ProfileSuggestionsTab({
  personId,
}: ProfileSuggestionsTabProps): React.ReactElement {
  const { i18n } = useTranslation();
  const isBn = !i18n.language.startsWith('en');
  const queryClient = useQueryClient();

  const [activeFilter, setActiveFilter] = useState<
    'all' | 'family' | 'profile' | 'links' | 'groups'
  >('all');

  // Modal state for one-click add relationship
  const [isAddRelOpen, setIsAddRelOpen] = useState(false);
  const [relTarget, setRelTarget] = useState<PersonResponse | null>(null);
  const [relCategory, setRelCategory] = useState<
    'family' | 'social' | 'power' | 'business' | 'conflict'
  >('social');
  const [relTypeCode, setRelTypeCode] = useState<string>('');
  const [relCustomLabel, setRelCustomLabel] = useState<string>('');
  const [actionSuccessMsg, setActionSuccessMsg] = useState<string | null>(null);

  // 1. Profile Suggestions
  const {
    data: profileData,
    isLoading: isProfileLoading,
    refetch: refetchProfile,
  } = useQuery<SuggestionListResponse>({
    queryKey: ['suggestions-person', personId],
    queryFn: () =>
      apiFetch<SuggestionListResponse>(`/api/v1/suggestions/person/${personId}`),
  });

  // 2. Family Inference Predictions
  const {
    data: familyData,
    isLoading: isFamilyLoading,
    refetch: refetchFamily,
  } = useQuery<SuggestionListResponse>({
    queryKey: ['predictions-family', personId],
    queryFn: () =>
      apiFetch<SuggestionListResponse>(
        `/api/v1/predictions/family?person_id=${personId}`
      ),
  });

  // 3. Secret Link Predictions
  const {
    data: linksData,
    isLoading: isLinksLoading,
    refetch: refetchLinks,
  } = useQuery<SuggestionListResponse>({
    queryKey: ['predictions-links', personId],
    queryFn: () =>
      apiFetch<SuggestionListResponse>(
        `/api/v1/predictions/links?person_id=${personId}`
      ),
  });

  // 4. Suggested Groups
  const {
    data: groupsData,
    isLoading: isGroupsLoading,
    refetch: refetchGroups,
  } = useQuery<SuggestionListResponse>({
    queryKey: ['suggestions-person-groups', personId],
    queryFn: () =>
      apiFetch<SuggestionListResponse>(
        `/api/v1/suggestions/person-groups/${personId}`
      ),
  });

  // Dismiss mutation
  const dismissMutation = useMutation({
    mutationFn: ({ key, kind }: { key: string; kind: string }) =>
      apiFetch('/api/v1/suggestions/dismiss', {
        method: 'POST',
        body: JSON.stringify({ key, kind }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suggestions-person', personId] });
      queryClient.invalidateQueries({ queryKey: ['predictions-family', personId] });
      queryClient.invalidateQueries({ queryKey: ['predictions-links', personId] });
      queryClient.invalidateQueries({ queryKey: ['suggestions-person-groups', personId] });
    },
  });

  // Add to group mutation
  const addToGroupMutation = useMutation({
    mutationFn: (groupId: string) =>
      apiFetch(`/api/v1/groups/${groupId}/members`, {
        method: 'POST',
        body: JSON.stringify({ person_id: personId }),
      }),
    onSuccess: () => {
      setActionSuccessMsg(isBn ? 'গ্রুপে সফলভাবে যুক্ত করা হয়েছে!' : 'Successfully added to group!');
      setTimeout(() => setActionSuccessMsg(null), 3000);
      queryClient.invalidateQueries({ queryKey: ['suggestions-person-groups', personId] });
      queryClient.invalidateQueries({ queryKey: ['person-groups', personId] });
    },
  });

  const handleDismiss = (key: string, kind: string) => {
    dismissMutation.mutate({ key, kind });
  };

  const handleAddRelationshipClick = (suggestion: SuggestionEnvelope) => {
    const candidate = suggestion.candidate;
    if (!candidate?.id) return;

    setRelTarget({
      id: candidate.id,
      full_name: candidate.full_name || '',
      nickname: candidate.nickname || null,
      address_detail: candidate.address_detail || null,
      occupation: candidate.occupation || null,
      gender: candidate.gender || 'unknown',
      birth_year: candidate.birth_year || null,
      is_self: false,
      sync_seq: 0,
      created_at: '',
      updated_at: '',
    });

    if (suggestion.kind === 'family_inference') {
      setRelCategory('family');
      setRelTypeCode(candidate.inferred_type || 'other');
      setRelCustomLabel(candidate.relation_label || '');
    } else if (candidate.predicted_category === 'family') {
      setRelCategory('family');
      setRelTypeCode('');
      setRelCustomLabel('');
    } else if (candidate.predicted_category === 'business') {
      setRelCategory('business');
      setRelTypeCode('');
      setRelCustomLabel('');
    } else {
      setRelCategory('social');
      setRelTypeCode('');
      setRelCustomLabel('');
    }

    setIsAddRelOpen(true);
  };

  const handleAddToGroupClick = (suggestion: SuggestionEnvelope) => {
    const groupId = suggestion.candidate?.id;
    if (!groupId) return;
    addToGroupMutation.mutate(groupId);
  };

  const handleRefreshAll = () => {
    refetchProfile();
    refetchFamily();
    refetchLinks();
    refetchGroups();
  };

  const isLoading = isProfileLoading || isFamilyLoading || isLinksLoading || isGroupsLoading;

  const profileItems: SuggestionEnvelope[] = Array.isArray(profileData)
    ? profileData
    : (profileData as any)?.items || [];
  const familyItems: SuggestionEnvelope[] = Array.isArray(familyData)
    ? familyData
    : (familyData as any)?.items || [];
  const linksItems: SuggestionEnvelope[] = Array.isArray(linksData)
    ? linksData
    : (linksData as any)?.items || [];
  const groupItems: SuggestionEnvelope[] = Array.isArray(groupsData)
    ? groupsData
    : (groupsData as any)?.items || [];

  const allItems: SuggestionEnvelope[] = [
    ...familyItems,
    ...profileItems,
    ...linksItems,
    ...groupItems,
  ];

  const getFilteredItems = (): SuggestionEnvelope[] => {
    switch (activeFilter) {
      case 'family':
        return familyItems;
      case 'profile':
        return profileItems;
      case 'links':
        return linksItems;
      case 'groups':
        return groupItems;
      default:
        return allItems;
    }
  };

  const filteredItems = getFilteredItems();

  return (
    <div className="space-y-6">
      {/* Action banner / alert */}
      {actionSuccessMsg && (
        <div className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs font-semibold text-emerald-800 dark:bg-emerald-950/40 dark:border-emerald-800 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4" />
          <span>{actionSuccessMsg}</span>
        </div>
      )}

      {/* Top Filter & Refresh bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setActiveFilter('all')}
            className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              activeFilter === 'all'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
            }`}
          >
            {isBn ? 'সব' : 'All'} ({allItems.length})
          </button>

          <button
            type="button"
            onClick={() => setActiveFilter('family')}
            className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              activeFilter === 'family'
                ? 'bg-purple-600 text-white shadow-sm'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
            }`}
          >
            <Heart className="h-3.5 w-3.5" />
            <span>{isBn ? 'পারিবারিক পূর্বাভাস' : 'Family Inference'}</span>
            <span>({familyItems.length})</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveFilter('profile')}
            className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              activeFilter === 'profile'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
            }`}
          >
            <Network className="h-3.5 w-3.5" />
            <span>{isBn ? 'প্রোফাইল পরামর্শ' : 'Profile Suggestions'}</span>
            <span>({profileItems.length})</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveFilter('links')}
            className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              activeFilter === 'links'
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            <span>{isBn ? 'গোপন সংযোগ' : 'Secret Links'}</span>
            <span>({linksItems.length})</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveFilter('groups')}
            className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
              activeFilter === 'groups'
                ? 'bg-emerald-600 text-white shadow-sm'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
            }`}
          >
            <FolderTree className="h-3.5 w-3.5" />
            <span>{isBn ? 'সম্ভাব্য গ্রুপ' : 'Suggested Groups'}</span>
            <span>({groupItems.length})</span>
          </button>
        </div>

        <button
          type="button"
          onClick={handleRefreshAll}
          disabled={isLoading}
          className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 transition"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin text-blue-600' : ''}`} />
          <span>{isBn ? 'রিফ্রেশ' : 'Refresh'}</span>
        </button>
      </div>

      {/* Main Grid Content */}
      {isLoading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="flex flex-col items-center gap-2 text-slate-400">
            <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
            <span className="text-xs">{isBn ? 'পরামর্শ লোড হচ্ছে...' : 'Loading suggestions...'}</span>
          </div>
        </div>
      ) : filteredItems.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-12 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
          <Sparkles className="mx-auto h-8 w-8 text-slate-300 dark:text-slate-600 mb-2" />
          <p className="font-semibold text-sm">
            {isBn ? 'কোনো নতুন পরামর্শ নেই' : 'No suggestions currently available'}
          </p>
          <p className="mt-1 text-slate-400">
            {isBn
              ? 'আরও সম্পর্ক, প্রতিষ্ঠান বা নোট যুক্ত করলে স্বয়ংক্রিয় পূর্বাভাস প্রদর্শিত হবে।'
              : 'Add more connections, institutions, or notes to generate automated suggestions.'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {filteredItems.map((item) => (
            <SuggestionCard
              key={item.key}
              suggestion={item}
              onDismiss={handleDismiss}
              onAddRelationship={handleAddRelationshipClick}
              onAddToGroup={handleAddToGroupClick}
              isDismissing={dismissMutation.isPending}
            />
          ))}
        </div>
      )}

      {/* Add Relationship Modal Pre-filled */}
      <AddRelationshipModal
        isOpen={isAddRelOpen}
        personId={personId}
        initialTarget={relTarget}
        initialCategory={relCategory}
        initialTypeCode={relTypeCode}
        initialCustomLabel={relCustomLabel}
        onClose={() => {
          setIsAddRelOpen(false);
          setRelTarget(null);
        }}
        onSuccess={() => {
          setIsAddRelOpen(false);
          setRelTarget(null);
          setActionSuccessMsg(isBn ? 'সম্পর্ক সফলভাবে যুক্ত করা হয়েছে!' : 'Relationship added successfully!');
          setTimeout(() => setActionSuccessMsg(null), 3000);
          queryClient.invalidateQueries({ queryKey: ['person-relationships', personId] });
          handleRefreshAll();
        }}
      />
    </div>
  );
}
