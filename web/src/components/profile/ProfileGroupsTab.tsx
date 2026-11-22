import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { FolderTree, Loader2, ArrowRight } from 'lucide-react';
import { apiFetch, type GroupResponse } from '../../api/client';

interface ProfileGroupsTabProps {
  personId: string;
}

export function ProfileGroupsTab({ personId }: ProfileGroupsTabProps): React.ReactElement {
  const { t } = useTranslation();

  const { data, isLoading, isError } = useQuery<GroupResponse[]>({
    queryKey: ['person-groups', personId],
    queryFn: () => apiFetch<GroupResponse[]>(`/api/v1/persons/${personId}/groups`),
  });

  const groups = data || [];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white">
          {t('profile.groups_tab')} ({groups.length})
        </h3>
      </div>

      {isLoading ? (
        <div className="flex h-36 items-center justify-center">
          <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          গ্রুপের তথ্য লোড করতে ব্যর্থ হয়েছে
        </div>
      ) : groups.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
          কোনো গ্রুপে সদস্যপদ পাওয়া যায়নি।
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {groups.map((group) => (
            <div
              key={group.id}
              className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-950"
            >
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-purple-50 text-purple-600 dark:bg-purple-950 dark:text-purple-400">
                  <FolderTree className="h-5 w-5" />
                </div>
                <div>
                  <h4 className="text-xs font-bold text-slate-900 dark:text-white">
                    {group.name}
                  </h4>
                  <div className="mt-1 flex items-center gap-2 text-[10px]">
                    <span className="rounded-md bg-slate-100 px-1.5 py-0.5 font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                      {group.kind}
                    </span>
                    {(group.depth ?? 0) > 0 && (
                      <span className="text-slate-400">স্তর: {group.depth}</span>
                    )}
                  </div>
                </div>
              </div>

              <a
                href={`/groups/${group.id}`}
                className="flex items-center gap-1 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
              >
                <span>{t('common.view')}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </a>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
