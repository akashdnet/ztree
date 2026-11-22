import React from 'react';
import { FolderTree, Plus, ChevronRight } from 'lucide-react';
import type { GroupResponse } from '../../api/client';

export interface GroupTreeNode extends GroupResponse {
  children?: GroupTreeNode[];
}

interface FamilyGroupTreeProps {
  tree: GroupTreeNode;
  onSelectGroup?: (groupId: string) => void;
  onAddSubGroup?: (parentGroupId: string) => void;
  selectedGroupId?: string;
}

export function FamilyGroupTree({
  tree,
  onSelectGroup,
  onAddSubGroup,
  selectedGroupId,
}: FamilyGroupTreeProps): React.ReactElement {
  const isSelected = selectedGroupId === tree.id;
  const canAddSubGroup = (tree.depth ?? 0) < 3;

  return (
    <div className="space-y-2">
      <div
        className={`flex items-center justify-between rounded-2xl border p-3 transition ${
          isSelected
            ? 'border-blue-500 bg-blue-50/50 dark:border-blue-700 dark:bg-blue-950/40'
            : 'border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-950'
        }`}
      >
        <div
          onClick={() => onSelectGroup && onSelectGroup(tree.id)}
          className="flex flex-1 cursor-pointer items-center gap-2.5 min-w-0"
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-purple-50 text-purple-600 dark:bg-purple-950 dark:text-purple-400">
            <FolderTree className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <div className="text-xs font-bold text-slate-900 dark:text-white truncate">
              {tree.name}
            </div>
            <div className="flex items-center gap-2 text-[10px] text-slate-400">
              <span>স্তর: {tree.depth ?? 0}</span>
              <span>•</span>
              <span>{tree.kind}</span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {canAddSubGroup && onAddSubGroup && (
            <button
              type="button"
              onClick={() => onAddSubGroup(tree.id)}
              title="উপ-গ্রুপ যোগ করুন"
              className="flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-900 transition"
            >
              <Plus className="h-3 w-3" />
              <span>উপ-গ্রুপ</span>
            </button>
          )}

          <a
            href={`/groups/${tree.id}`}
            title="গ্রুপ পেজে যান"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <ChevronRight className="h-4 w-4" />
          </a>
        </div>
      </div>

      {/* Render children sub-groups recursively */}
      {tree.children && tree.children.length > 0 && (
        <div className="ml-5 border-l-2 border-purple-200 pl-3 dark:border-purple-900 space-y-2">
          {tree.children.map((child) => (
            <FamilyGroupTree
              key={child.id}
              tree={child}
              onSelectGroup={onSelectGroup}
              onAddSubGroup={onAddSubGroup}
              selectedGroupId={selectedGroupId}
            />
          ))}
        </div>
      )}
    </div>
  );
}
