import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  FolderTree,
  ArrowLeft,
  Users,
  Link2,
  Plus,
  Loader2,
  Trash2,
  ArrowRightLeft,
  Search,
  ExternalLink,
  Sparkles,
} from 'lucide-react';
import {
  apiFetch,
  type GroupResponse,
  type Schemas,
  type PersonResponse,
} from '../api/client';
import { FamilyGroupTree, type GroupTreeNode } from '../components/groups/FamilyGroupTree';
import { GroupFormModal } from '../components/groups/GroupFormModal';
import { GroupMemberMoveModal } from '../components/groups/GroupMemberMoveModal';
import { GroupLinkModal } from '../components/groups/GroupLinkModal';
import { GroupSuggestionsTab } from '../components/groups/GroupSuggestionsTab';

type GroupMemberResponse = Schemas['GroupMemberResponse'];
type GroupLinkResponse = Schemas['GroupLinkResponse'];

export function GroupDetailPage(): React.ReactElement {
  const { id } = useParams<{ id: string }>();
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<'tree' | 'members' | 'links' | 'suggestions'>('tree');
  const [effectiveMembers, setEffectiveMembers] = useState(false);

  const [isAddSubModalOpen, setIsAddSubModalOpen] = useState(false);
  const [isAddLinkModalOpen, setIsAddLinkModalOpen] = useState(false);
  const [selectedSubParentId, setSelectedSubParentId] = useState<string | null>(null);

  // Moving member state
  const [movingMember, setMovingMember] = useState<{
    personId: string;
    personName: string;
  } | null>(null);

  // Adding member state
  const [isAddMemberOpen, setIsAddMemberOpen] = useState(false);
  const [memberQuery, setMemberQuery] = useState('');
  const [memberCandidates, setMemberCandidates] = useState<PersonResponse[]>([]);
  const [selectedPerson, setSelectedPerson] = useState<PersonResponse | null>(null);
  const [memberRole, setMemberRole] = useState('');
  const [memberError, setMemberError] = useState<string | null>(null);

  // Group details
  const {
    data: group,
    isLoading: isGroupLoading,
    isError: isGroupError,
  } = useQuery<GroupResponse>({
    queryKey: ['group', id],
    queryFn: () => apiFetch<GroupResponse>(`/api/v1/groups/${id}`),
    enabled: !!id,
  });

  // Group recursive tree
  const {
    data: treeData,
    isLoading: isTreeLoading,
    refetch: refetchTree,
  } = useQuery<GroupTreeNode>({
    queryKey: ['group-tree', id],
    queryFn: () => apiFetch<GroupTreeNode>(`/api/v1/groups/${id}/tree`),
    enabled: !!id,
  });

  // Group members
  const {
    data: membersData,
    isLoading: isMembersLoading,
    refetch: refetchMembers,
  } = useQuery<GroupMemberResponse[]>({
    queryKey: ['group-members', id, effectiveMembers],
    queryFn: () =>
      apiFetch<GroupMemberResponse[]>(
        `/api/v1/groups/${id}/members?effective=${effectiveMembers}`
      ),
    enabled: !!id,
  });

  // Group kinship links
  const {
    data: linksData,
    isLoading: isLinksLoading,
    refetch: refetchLinks,
  } = useQuery<GroupLinkResponse[]>({
    queryKey: ['group-links', id],
    queryFn: () => apiFetch<GroupLinkResponse[]>(`/api/v1/group-links?group_id=${id}`),
    enabled: !!id,
  });

  // Flatten tree to get all available sub-groups for Move Member modal
  const flattenTree = (node?: GroupTreeNode | null): GroupResponse[] => {
    if (!node) return [];
    const list: GroupResponse[] = [node];
    if (node.children) {
      node.children.forEach((c) => {
        list.push(...flattenTree(c));
      });
    }
    return list;
  };

  const availableTreeGroups = flattenTree(treeData);

  // Search person to add as member
  React.useEffect(() => {
    if (!memberQuery || memberQuery.trim().length < 1 || selectedPerson) {
      setMemberCandidates([]);
      return;
    }

    let active = true;
    apiFetch<{ items: PersonResponse[] }>(
      `/api/v1/persons?q=${encodeURIComponent(memberQuery)}&limit=5`
    )
      .then((res) => {
        if (active) setMemberCandidates(res.items || []);
      })
      .catch(() => {
        if (active) setMemberCandidates([]);
      });

    return () => {
      active = false;
    };
  }, [memberQuery, selectedPerson]);

  const removeMemberMutation = useMutation({
    mutationFn: (personId: string) =>
      apiFetch(`/api/v1/groups/${id}/members/${personId}`, {
        method: 'DELETE',
      }),
    onSuccess: () => {
      refetchMembers();
      queryClient.invalidateQueries({ queryKey: ['group-members', id] });
    },
  });

  const deleteLinkMutation = useMutation({
    mutationFn: (linkId: string) =>
      apiFetch(`/api/v1/group-links/${linkId}`, {
        method: 'DELETE',
      }),
    onSuccess: () => {
      refetchLinks();
    },
  });

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPerson || !id) return;

    setMemberError(null);
    try {
      await apiFetch(`/api/v1/groups/${id}/members`, {
        method: 'POST',
        body: JSON.stringify({
          person_id: selectedPerson.id,
          role_label: memberRole.trim() || null,
        }),
      });
      setIsAddMemberOpen(false);
      setSelectedPerson(null);
      setMemberRole('');
      setMemberQuery('');
      refetchMembers();
    } catch (err: any) {
      setMemberError(err.message || 'সদস্য যোগ করতে ব্যর্থ হয়েছে');
    }
  };

  if (isGroupLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-purple-600" />
      </div>
    );
  }

  if (isGroupError || !group) {
    return (
      <div className="rounded-3xl border border-red-200 bg-red-50 p-12 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
        <p className="font-semibold text-sm">গ্রুপ খুঁজে পাওয়া যায়নি।</p>
        <button
          type="button"
          onClick={() => navigate('/groups')}
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-purple-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-purple-700 transition"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>তালিকায় ফিরে যান</span>
        </button>
      </div>
    );
  }

  const members = membersData || [];
  const links = linksData || [];

  return (
    <div className="space-y-6">
      {/* Back button */}
      <div>
        <button
          type="button"
          onClick={() => navigate('/groups')}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white transition"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>{t('groups.title')}</span>
        </button>
      </div>

      {/* Header */}
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-950 sm:p-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-4">
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-purple-50 text-purple-600 dark:bg-purple-950 dark:text-purple-400">
              <FolderTree className="h-8 w-8" />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                  {group.name}
                </h1>
                <span className="rounded-lg bg-purple-50 px-2.5 py-0.5 text-xs font-bold text-purple-700 dark:bg-purple-950 dark:text-purple-300">
                  {group.kind}
                </span>
                <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                  স্তর: {group.depth ?? 0}
                </span>
              </div>
            </div>
          </div>

          {(group.depth ?? 0) < 3 && (
            <button
              type="button"
              onClick={() => {
                setSelectedSubParentId(group.id);
                setIsAddSubModalOpen(true);
              }}
              className="flex items-center gap-1.5 rounded-xl bg-purple-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-purple-500/20 hover:bg-purple-700 transition self-start"
            >
              <Plus className="h-4 w-4" />
              <span>উপ-গ্রুপ তৈরি করুন</span>
            </button>
          )}
        </div>
      </div>

      {/* Section Tabs */}
      <div className="flex gap-2 border-b border-slate-200 dark:border-slate-800">
        <button
          type="button"
          onClick={() => setActiveTab('tree')}
          className={`flex items-center gap-1.5 border-b-2 px-4 py-3 text-xs font-bold transition ${
            activeTab === 'tree'
              ? 'border-purple-600 text-purple-600 dark:border-purple-400 dark:text-purple-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400'
          }`}
        >
          <FolderTree className="h-4 w-4" />
          <span>{t('groups.tree_view')}</span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('members')}
          className={`flex items-center gap-1.5 border-b-2 px-4 py-3 text-xs font-bold transition ${
            activeTab === 'members'
              ? 'border-purple-600 text-purple-600 dark:border-purple-400 dark:text-purple-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400'
          }`}
        >
          <Users className="h-4 w-4" />
          <span>
            {t('groups.members')} ({members.length})
          </span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('links')}
          className={`flex items-center gap-1.5 border-b-2 px-4 py-3 text-xs font-bold transition ${
            activeTab === 'links'
              ? 'border-purple-600 text-purple-600 dark:border-purple-400 dark:text-purple-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400'
          }`}
        >
          <Link2 className="h-4 w-4" />
          <span>
            {t('groups.group_links')} ({links.length})
          </span>
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('suggestions')}
          className={`flex items-center gap-1.5 border-b-2 px-4 py-3 text-xs font-bold transition ${
            activeTab === 'suggestions'
              ? 'border-purple-600 text-purple-600 dark:border-purple-400 dark:text-purple-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400'
          }`}
        >
          <Sparkles className="h-4 w-4" />
          <span>{t('groups.suggestions_tab', 'সদস্য পরামর্শ')}</span>
        </button>
      </div>

      {/* Tab: Tree View */}
      {activeTab === 'tree' && (
        <div className="space-y-4">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-950">
            {isTreeLoading ? (
              <div className="flex h-36 items-center justify-center">
                <Loader2 className="h-5 w-5 animate-spin text-purple-600" />
              </div>
            ) : treeData ? (
              <FamilyGroupTree
                tree={treeData}
                selectedGroupId={group.id}
                onAddSubGroup={(parentId) => {
                  setSelectedSubParentId(parentId);
                  setIsAddSubModalOpen(true);
                }}
              />
            ) : (
              <div className="text-center text-xs text-slate-400">
                বৃক্ষের তথ্য পাওয়া যায়নি
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab: Members List */}
      {activeTab === 'members' && (
        <div className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            {/* Direct vs Effective toggle */}
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setEffectiveMembers(false)}
                className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                  !effectiveMembers
                    ? 'bg-purple-600 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                }`}
              >
                সরাসরি সদস্য (Direct)
              </button>
              <button
                type="button"
                onClick={() => setEffectiveMembers(true)}
                className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                  effectiveMembers
                    ? 'bg-purple-600 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                }`}
              >
                উপ-গ্রুপসহ মোট (Effective)
              </button>
            </div>

            <button
              type="button"
              onClick={() => setIsAddMemberOpen(true)}
              className="flex items-center gap-1.5 rounded-xl bg-purple-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-purple-700 transition"
            >
              <Plus className="h-3.5 w-3.5" />
              <span>সদস্য যোগ করুন</span>
            </button>
          </div>

          {/* Add member inline / dialog */}
          {isAddMemberOpen && (
            <div className="rounded-2xl border border-purple-200 bg-purple-50/50 p-4 dark:border-purple-900/40 dark:bg-purple-950/20">
              <h4 className="text-xs font-bold text-slate-900 dark:text-white mb-2">
                নতুন সদস্য যুক্ত করুন (Family Validation enforced)
              </h4>

              {memberError && (
                <div className="mb-2 text-xs font-medium text-red-600">
                  {memberError}
                </div>
              )}

              <form onSubmit={handleAddMember} className="space-y-3">
                <div className="relative">
                  {selectedPerson ? (
                    <div className="flex items-center justify-between rounded-xl bg-white p-2.5 dark:bg-slate-900 border border-purple-200 dark:border-purple-800">
                      <span className="text-xs font-bold text-slate-900 dark:text-white">
                        {selectedPerson.full_name}
                      </span>
                      <button
                        type="button"
                        onClick={() => setSelectedPerson(null)}
                        className="text-xs text-purple-600 hover:underline"
                      >
                        পরিবর্তন
                      </button>
                    </div>
                  ) : (
                    <div className="relative">
                      <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
                      <input
                        type="text"
                        value={memberQuery}
                        onChange={(e) => setMemberQuery(e.target.value)}
                        placeholder="ব্যক্তি খুঁজুন (নাম বা ফোন)..."
                        className="block w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs font-medium focus:border-purple-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />
                      {memberCandidates.length > 0 && (
                        <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-40 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
                          {memberCandidates.map((p) => (
                            <button
                              key={p.id}
                              type="button"
                              onClick={() => {
                                setSelectedPerson(p);
                                setMemberCandidates([]);
                              }}
                              className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-purple-50 dark:hover:bg-purple-950/60"
                            >
                              <span className="font-semibold text-slate-900 dark:text-white">
                                {p.full_name}
                              </span>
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

                <div>
                  <input
                    type="text"
                    value={memberRole}
                    onChange={(e) => setMemberRole(e.target.value)}
                    placeholder="ভূমিকা / পদবী (যেমন: পরিবারের প্রধান, জ্যেষ্ঠ পুত্র)"
                    className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-purple-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                  />
                </div>

                <div className="flex items-center justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setIsAddMemberOpen(false);
                      setSelectedPerson(null);
                      setMemberError(null);
                    }}
                    className="rounded-lg border px-3 py-1.5 text-xs font-semibold"
                  >
                    বাতিল
                  </button>
                  <button
                    type="submit"
                    className="rounded-lg bg-purple-600 px-4 py-1.5 text-xs font-semibold text-white"
                  >
                    যোগ করুন
                  </button>
                </div>
              </form>
            </div>
          )}

          {isMembersLoading ? (
            <div className="flex h-36 items-center justify-center">
              <Loader2 className="h-5 w-5 animate-spin text-purple-600" />
            </div>
          ) : members.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-400 dark:border-slate-800 dark:bg-slate-950">
              কোনো সদস্য পাওয়া যায়নি।
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {members.map((m) => {
                const p = m.person;
                return (
                  <div
                    key={m.id}
                    className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-950"
                  >
                    <div className="flex items-center gap-3">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-purple-100 text-xs font-bold text-purple-700 dark:bg-purple-950 dark:text-purple-300">
                        {p?.full_name.slice(0, 2).toUpperCase() || 'P'}
                      </div>
                      <div>
                        <a
                          href={`/persons/${m.person_id}`}
                          className="text-xs font-bold text-slate-900 hover:text-purple-600 dark:text-white dark:hover:text-purple-400 transition"
                        >
                          {p?.full_name || 'সদস্য'}
                        </a>
                        {m.role_label && (
                          <p className="text-[11px] font-semibold text-purple-600 dark:text-purple-400">
                            {m.role_label}
                          </p>
                        )}
                        {m.note && (
                          <p className="text-[10px] text-slate-400">{m.note}</p>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-1">
                      {/* Move Member button */}
                      {availableTreeGroups.length > 1 && (
                        <button
                          type="button"
                          onClick={() =>
                            setMovingMember({
                              personId: m.person_id,
                              personName: p?.full_name || 'সদস্য',
                            })
                          }
                          title={t('groups.move_member')}
                          className="rounded-lg p-1.5 text-slate-400 hover:bg-amber-50 hover:text-amber-600 dark:hover:bg-amber-950/40 dark:hover:text-amber-400 transition"
                        >
                          <ArrowRightLeft className="h-4 w-4" />
                        </button>
                      )}

                      {/* Remove Member */}
                      <button
                        type="button"
                        onClick={() => {
                          if (confirm('আপনি কি এই সদস্যকে গ্রুপ থেকে সরাতে চান?')) {
                            removeMemberMutation.mutate(m.person_id);
                          }
                        }}
                        title={t('common.delete')}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab: Kinship Links */}
      {activeTab === 'links' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              {t('groups.group_links')} ({links.length})
            </h3>
            <button
              type="button"
              onClick={() => setIsAddLinkModalOpen(true)}
              className="flex items-center gap-1.5 rounded-xl bg-purple-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-purple-700 transition"
            >
              <Plus className="h-3.5 w-3.5" />
              <span>{t('groups.add_link')}</span>
            </button>
          </div>

          {isLinksLoading ? (
            <div className="flex h-36 items-center justify-center">
              <Loader2 className="h-5 w-5 animate-spin text-purple-600" />
            </div>
          ) : links.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-400 dark:border-slate-800 dark:bg-slate-950">
              কোনো আত্মীয়তার যোগসূত্র পাওয়া যায়নি।
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {links.map((link) => {
                const targetGroupId =
                  link.from_group_id === group.id ? link.to_group_id : link.from_group_id;
                const targetGroupName =
                  link.from_group_id === group.id
                    ? link.to_group_name
                    : link.from_group_name;

                return (
                  <div
                    key={link.id}
                    className="flex items-start justify-between rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-950"
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="rounded-md bg-purple-100 px-2 py-0.5 text-xs font-bold text-purple-800 dark:bg-purple-950 dark:text-purple-300">
                          {link.label_bn} ({link.label_en})
                        </span>
                      </div>
                      <a
                        href={`/groups/${targetGroupId}`}
                        className="inline-flex items-center gap-1 text-xs font-bold text-slate-900 hover:text-purple-600 dark:text-white dark:hover:text-purple-400"
                      >
                        <span>{targetGroupName || 'অপর গ্রুপ'}</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                      {link.note && (
                        <p className="text-[11px] text-slate-500">{link.note}</p>
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        if (confirm('আপনি কি এই লিংকটি মুছে ফেলতে চান?')) {
                          deleteLinkMutation.mutate(link.id);
                        }
                      }}
                      className="rounded-lg p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Tab: Suggestions */}
      {activeTab === 'suggestions' && (
        <GroupSuggestionsTab
          groupId={id!}
          onMemberAdded={() => {
            refetchMembers();
            refetchTree();
          }}
        />
      )}

      {/* Add Sub-group Modal */}
      <GroupFormModal
        isOpen={isAddSubModalOpen}
        parentGroupId={selectedSubParentId}
        defaultKind={group.kind as any}
        onClose={() => setIsAddSubModalOpen(false)}
        onSuccess={() => {
          refetchTree();
          queryClient.invalidateQueries({ queryKey: ['suggestions-group', id] });
          setActiveTab('suggestions');
        }}
      />

      {/* Move Member Modal */}
      {movingMember && (
        <GroupMemberMoveModal
          isOpen={!!movingMember}
          currentGroupId={group.id}
          personId={movingMember.personId}
          personName={movingMember.personName}
          availableGroups={availableTreeGroups}
          onClose={() => setMovingMember(null)}
          onSuccess={() => {
            refetchMembers();
            refetchTree();
          }}
        />
      )}

      {/* Add Group Link Modal */}
      <GroupLinkModal
        isOpen={isAddLinkModalOpen}
        currentGroupId={group.id}
        onClose={() => setIsAddLinkModalOpen(false)}
        onSuccess={() => refetchLinks()}
      />
    </div>
  );
}
