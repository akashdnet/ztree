import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Users,
  Loader2,
  RefreshCw,
  Sparkles,
  CheckCircle2,
} from 'lucide-react';
import {
  apiFetch,
  type SuggestionListResponse,
  type SuggestionEnvelope,
} from '../../api/client';
import { SuggestionCard } from '../suggestions/SuggestionCard';

interface GroupSuggestionsTabProps {
  groupId: string;
  onMemberAdded?: () => void;
}

export function GroupSuggestionsTab({
  groupId,
  onMemberAdded,
}: GroupSuggestionsTabProps): React.ReactElement {
  const { i18n } = useTranslation();
  const isBn = !i18n.language.startsWith('en');
  const queryClient = useQueryClient();

  const [actionSuccessMsg, setActionSuccessMsg] = useState<string | null>(null);

  const { data, isLoading, refetch, isError } = useQuery<SuggestionListResponse>({
    queryKey: ['suggestions-group', groupId],
    queryFn: () =>
      apiFetch<SuggestionListResponse>(`/api/v1/suggestions/group/${groupId}`),
  });

  const addMemberMutation = useMutation({
    mutationFn: (personId: string) =>
      apiFetch(`/api/v1/groups/${groupId}/members`, {
        method: 'POST',
        body: JSON.stringify({ person_id: personId }),
      }),
    onSuccess: () => {
      setActionSuccessMsg(
        isBn ? 'সদস্য গ্রুপে সফলভাবে যুক্ত হয়েছেন!' : 'Member successfully added to group!'
      );
      setTimeout(() => setActionSuccessMsg(null), 3000);
      queryClient.invalidateQueries({ queryKey: ['suggestions-group', groupId] });
      queryClient.invalidateQueries({ queryKey: ['group-members', groupId] });
      if (onMemberAdded) onMemberAdded();
    },
  });

  const dismissMutation = useMutation({
    mutationFn: ({ key, kind }: { key: string; kind: string }) =>
      apiFetch('/api/v1/suggestions/dismiss', {
        method: 'POST',
        body: JSON.stringify({ key, kind }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['suggestions-group', groupId] });
    },
  });

  const handleAddToGroup = (suggestion: SuggestionEnvelope) => {
    const candidateId = suggestion.candidate?.id;
    if (!candidateId) return;
    addMemberMutation.mutate(candidateId);
  };

  const handleDismiss = (key: string, kind: string) => {
    dismissMutation.mutate({ key, kind });
  };

  const items = data?.items || [];

  return (
    <div className="space-y-6">
      {/* Action banner */}
      {actionSuccessMsg && (
        <div className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs font-semibold text-emerald-800 dark:bg-emerald-950/40 dark:border-emerald-800 dark:text-emerald-300">
          <CheckCircle2 className="h-4 w-4" />
          <span>{actionSuccessMsg}</span>
        </div>
      )}

      {/* Header bar */}
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
            <span>{isBn ? 'প্রস্তাবিত সদস্যসমূহ' : 'Suggested Members'}</span>
            <span>({items.length})</span>
          </h3>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            {isBn
              ? 'গ্রুপের বিদ্যমান সদস্যদের সাথে সম্পর্কিত ব্যক্তিদের স্বয়ংক্রিয় সুপারিশ'
              : 'Automated suggestions based on kinship and relationship edges with existing members'}
          </p>
        </div>

        <button
          type="button"
          onClick={() => refetch()}
          disabled={isLoading}
          className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 transition"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin text-emerald-600' : ''}`} />
          <span>{isBn ? 'রিফ্রেশ' : 'Refresh'}</span>
        </button>
      </div>

      {isLoading ? (
        <div className="flex h-48 items-center justify-center">
          <div className="flex flex-col items-center gap-2 text-slate-400">
            <Loader2 className="h-6 w-6 animate-spin text-emerald-600" />
            <span className="text-xs">
              {isBn ? 'সদস্য পরামর্শ লোড হচ্ছে...' : 'Loading member suggestions...'}
            </span>
          </div>
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          {isBn ? 'পরামর্শ লোড করতে ব্যর্থ হয়েছে।' : 'Failed to load member suggestions.'}
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-12 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
          <Users className="mx-auto h-8 w-8 text-slate-300 dark:text-slate-600 mb-2" />
          <p className="font-semibold text-sm">
            {isBn ? 'কোনো নতুন সদস্য পরামর্শ নেই' : 'No member suggestions available'}
          </p>
          <p className="mt-1 text-slate-400">
            {isBn
              ? 'গ্রুপের সদস্যদের আরও পারিবারিক সম্পর্ক যুক্ত করলে এখানে নতুন সুপারিশ আসবে।'
              : 'Add more family edges for group members to generate recommendations.'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {items.map((item) => (
            <SuggestionCard
              key={item.key}
              suggestion={item}
              onDismiss={handleDismiss}
              onAddToGroup={handleAddToGroup}
              isDismissing={dismissMutation.isPending}
            />
          ))}
        </div>
      )}
    </div>
  );
}
