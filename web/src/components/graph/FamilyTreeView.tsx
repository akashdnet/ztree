import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import {
  apiFetch,
  type FamilyGraphResponse,
  type FamilyGroupNode,
  type GroupResponse,
} from '../../api/client';

interface FamilyTreeViewProps {
  initialGroupId?: string;
}

export function FamilyTreeView({ initialGroupId }: FamilyTreeViewProps): React.ReactElement {
  const { t } = useTranslation();
  const [selectedGroupId, setSelectedGroupId] = useState<string>(initialGroupId || '');

  // 1. Fetch available family groups
  const { data: groupsData, isLoading: isLoadingGroups } = useQuery({
    queryKey: ['groups', 'family-list'],
    queryFn: () => apiFetch<{ items: GroupResponse[] }>('/api/v1/groups?kind=family&limit=50'),
  });

  const familyGroups = groupsData?.items || [];

  // Auto-select first group if none selected
  React.useEffect(() => {
    if (!selectedGroupId && familyGroups.length > 0) {
      setSelectedGroupId(familyGroups[0].id);
    }
  }, [familyGroups, selectedGroupId]);

  // 2. Fetch family graph tree for selected group
  const {
    data: treeData,
    isLoading: isLoadingTree,
    error,
  } = useQuery({
    queryKey: ['graph', 'family', selectedGroupId],
    queryFn: () => apiFetch<FamilyGraphResponse>(`/api/v1/graph/family/${selectedGroupId}`),
    enabled: !!selectedGroupId,
  });

  const renderGroupCard = (node: FamilyGroupNode, depth: number = 1): React.ReactElement => {
    return (
      <div
        key={node.id}
        className={`relative rounded-xl border transition-all duration-200 shadow-sm ${
          depth === 1
            ? 'bg-white dark:bg-gray-900 border-indigo-200 dark:border-indigo-800 p-5'
            : depth === 2
            ? 'bg-indigo-50/50 dark:bg-gray-800/60 border-purple-200 dark:border-purple-800 p-4 ml-6 md:ml-10'
            : 'bg-purple-50/50 dark:bg-gray-800/40 border-gray-200 dark:border-gray-700 p-3 ml-6 md:ml-10'
        }`}
      >
        {/* Depth connector line */}
        {depth > 1 && (
          <div className="absolute -left-6 md:-left-10 top-6 w-6 md:w-10 h-0.5 bg-indigo-300 dark:bg-indigo-700" />
        )}

        {/* Group Header */}
        <div className="flex items-center justify-between flex-wrap gap-2 pb-3 border-b border-gray-100 dark:border-gray-800">
          <div className="flex items-center gap-2">
            <span className="text-xl">
              {depth === 1 ? '🏛️' : depth === 2 ? '🏡' : '🌱'}
            </span>
            <div>
              <div className="flex items-center gap-2">
                <h4 className="font-bold text-gray-900 dark:text-gray-100 text-base md:text-lg">
                  {node.name}
                </h4>
                <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-700 dark:bg-indigo-900/50 dark:text-indigo-300">
                  Level {depth}
                </span>
              </div>
              <p className="text-xs text-gray-400 font-mono">
                ID: {node.id.slice(0, 8)}...
              </p>
            </div>
          </div>
          <Link
            to={`/groups/${node.id}`}
            className="text-xs text-indigo-600 hover:text-indigo-800 dark:text-indigo-400 font-medium hover:underline"
          >
            Manage Group ➔
          </Link>
        </div>

        {/* Members Section */}
        <div className="py-3">
          <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-2 uppercase tracking-wider">
            {t('graph.members', 'Members')} ({node.members.length})
          </p>
          {node.members.length === 0 ? (
            <p className="text-xs text-gray-400 italic">No direct members in this sub-group.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {node.members.map((member) => (
                <Link
                  key={member.id}
                  to={`/persons/${member.id}`}
                  className="inline-flex items-center gap-2 p-1.5 pr-3 rounded-full bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 hover:border-indigo-400 transition shadow-xs"
                >
                  <div className="w-6 h-6 rounded-full bg-indigo-600 text-white flex items-center justify-center text-[10px] font-bold overflow-hidden">
                    {member.photo_thumb_url ? (
                      <img
                        src={member.photo_thumb_url}
                        alt={member.full_name}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      member.full_name.slice(0, 2).toUpperCase()
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs font-medium text-gray-800 dark:text-gray-200">
                      {member.full_name}
                    </span>
                    {member.role_label && (
                      <span className="text-[10px] text-gray-500 dark:text-gray-400 bg-gray-100 dark:bg-gray-700 px-1.5 py-0.5 rounded">
                        {member.role_label}
                      </span>
                    )}
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>

        {/* Children Sub-groups */}
        {node.children && node.children.length > 0 && (
          <div className="pt-2 space-y-4">
            <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">
              {t('graph.sub_groups', 'Sub-groups')} ({node.children.length})
            </p>
            <div className="space-y-4">
              {node.children.map((child) => renderGroupCard(child, depth + 1))}
            </div>
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="space-y-6">
      {/* Group Picker Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-xl bg-white dark:bg-gray-900 border border-gray-200 dark:border-gray-800 shadow-sm">
        <div className="flex items-center gap-3">
          <span className="text-2xl">🌳</span>
          <div>
            <h3 className="font-bold text-gray-900 dark:text-gray-100 text-base">
              {t('graph.family_view', 'Family Tree')}
            </h3>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Visualize recursive kinship branches and family sub-groups
            </p>
          </div>
        </div>

        {/* Group Selector Dropdown */}
        <div className="flex items-center gap-2 min-w-[240px]">
          <select
            value={selectedGroupId}
            onChange={(e) => setSelectedGroupId(e.target.value)}
            disabled={isLoadingGroups || familyGroups.length === 0}
            className="w-full text-xs p-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-indigo-500"
          >
            {familyGroups.length === 0 ? (
              <option value="">No family groups found</option>
            ) : (
              familyGroups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name} ({g.member_count} members)
                </option>
              ))
            )}
          </select>
        </div>
      </div>

      {/* Main Tree Container */}
      {isLoadingTree ? (
        <div className="p-12 text-center text-sm text-gray-500">
          {t('graph.loading', 'Loading graph...')}
        </div>
      ) : error ? (
        <div className="p-6 rounded-xl bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-300 text-sm">
          Failed to load family hierarchy tree.
        </div>
      ) : treeData?.root ? (
        <div className="space-y-4">{renderGroupCard(treeData.root, 1)}</div>
      ) : (
        <div className="p-8 text-center text-gray-500">
          {t('graph.empty_family', 'No family groups available to visualize.')}
        </div>
      )}
    </div>
  );
}
