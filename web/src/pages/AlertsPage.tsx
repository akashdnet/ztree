import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Calendar,
  Clock,
  Flame,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  ShieldAlert,
  TrendingDown,
  Users,
} from 'lucide-react';
import {
  apiFetch,
  type AlertsResponse,
  type DuplicateCandidatePair,
  type DuplicateCandidatesResponse,
  type StressClusterResponse,
  type TimePatternsResponse,
} from '../api/client';
import { MergeWizardModal } from '../components/intel/MergeWizardModal';

export function AlertsPage(): React.ReactElement {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [activeTab, setActiveTab] = useState<'alerts' | 'stress' | 'duplicates' | 'time'>('alerts');
  const [selectedPair, setSelectedPair] = useState<DuplicateCandidatePair | null>(null);
  const [isMergeModalOpen, setIsMergeModalOpen] = useState(false);
  const [createdGroupMsg, setCreatedGroupMsg] = useState<string | null>(null);

  // Queries
  const {
    data: alertsData,
    isLoading: isAlertsLoading,
    refetch: refetchAlerts,
  } = useQuery<AlertsResponse>({
    queryKey: ['intel-alerts'],
    queryFn: () => apiFetch<AlertsResponse>('/api/v1/intel/alerts'),
  });

  const {
    data: stressData,
    isLoading: isStressLoading,
    refetch: refetchStress,
  } = useQuery<StressClusterResponse>({
    queryKey: ['intel-stress'],
    queryFn: () => apiFetch<StressClusterResponse>('/api/v1/intel/stress-clusters'),
  });

  const {
    data: dupData,
    isLoading: isDupLoading,
    refetch: refetchDuplicates,
  } = useQuery<DuplicateCandidatesResponse>({
    queryKey: ['intel-duplicates'],
    queryFn: () => apiFetch<DuplicateCandidatesResponse>('/api/v1/intel/duplicates'),
  });

  const {
    data: timeData,
    isLoading: isTimeLoading,
    refetch: refetchTime,
  } = useQuery<TimePatternsResponse>({
    queryKey: ['intel-time-patterns'],
    queryFn: () => apiFetch<TimePatternsResponse>('/api/v1/intel/time-patterns'),
  });

  // Create Group from Auto-Cluster Mutation
  const createGroupMutation = useMutation({
    mutationFn: async (cluster: { suggested_name: string; suggested_kind: string; members: Array<{ id: string }> }) => {
      // 1. Create group
      const grp = await apiFetch<{ id: string }>('/api/v1/groups', {
        method: 'POST',
        body: JSON.stringify({
          name: cluster.suggested_name,
          kind: cluster.suggested_kind || 'custom',
        }),
      });
      // 2. Add members
      for (const m of cluster.members) {
        await apiFetch(`/api/v1/groups/${grp.id}/members`, {
          method: 'POST',
          body: JSON.stringify({ person_id: m.id }),
        });
      }
      return grp;
    },
    onSuccess: () => {
      setCreatedGroupMsg(t('intel.group_created'));
      queryClient.invalidateQueries({ queryKey: ['intel-alerts'] });
      setTimeout(() => setCreatedGroupMsg(null), 4000);
    },
  });

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-5">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShieldAlert className="h-6 w-6 text-red-600 dark:text-red-400" />
            <span>{t('intel.title')}</span>
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            {t('intel.subtitle')}
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            refetchAlerts();
            refetchStress();
            refetchDuplicates();
            refetchTime();
          }}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-800 dark:text-slate-200 transition"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          <span>{t('suggestions.refresh')}</span>
        </button>
      </div>

      {createdGroupMsg && (
        <div className="rounded-2xl border border-green-200 bg-green-50 p-4 text-xs font-semibold text-green-800 dark:border-green-900/40 dark:bg-green-950/30 dark:text-green-300">
          {createdGroupMsg}
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-slate-200 dark:border-slate-800 gap-2 overflow-x-auto">
        <button
          type="button"
          onClick={() => setActiveTab('alerts')}
          className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition whitespace-nowrap ${
            activeTab === 'alerts'
              ? 'border-red-600 text-red-600 dark:border-red-400 dark:text-red-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400'
          }`}
        >
          <ShieldAlert className="h-4 w-4" />
          <span>{t('intel.tabs.alerts')}</span>
          {alertsData && alertsData.total_alerts > 0 && (
            <span className="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-bold text-red-600 dark:bg-red-950 dark:text-red-400">
              {alertsData.total_alerts}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('stress')}
          className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition whitespace-nowrap ${
            activeTab === 'stress'
              ? 'border-orange-600 text-orange-600 dark:border-orange-400 dark:text-orange-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400'
          }`}
        >
          <Flame className="h-4 w-4" />
          <span>{t('intel.tabs.stress')}</span>
          {stressData && stressData.total_clusters > 0 && (
            <span className="rounded-full bg-orange-100 px-2 py-0.5 text-[10px] font-bold text-orange-600 dark:bg-orange-950 dark:text-orange-400">
              {stressData.total_clusters}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('duplicates')}
          className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition whitespace-nowrap ${
            activeTab === 'duplicates'
              ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400'
          }`}
        >
          <Layers className="h-4 w-4" />
          <span>{t('intel.tabs.duplicates')}</span>
          {dupData && dupData.total > 0 && (
            <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              {dupData.total}
            </span>
          )}
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('time')}
          className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition whitespace-nowrap ${
            activeTab === 'time'
              ? 'border-purple-600 text-purple-600 dark:border-purple-400 dark:text-purple-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400'
          }`}
        >
          <Clock className="h-4 w-4" />
          <span>{t('intel.tabs.time_patterns')}</span>
        </button>
      </div>

      {/* Tab 1: Threats & Balance Alerts */}
      {activeTab === 'alerts' && (
        <div className="space-y-6">
          {isAlertsLoading ? (
            <div className="flex h-40 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
            </div>
          ) : !alertsData || alertsData.total_alerts === 0 ? (
            <div className="rounded-3xl border border-slate-200 bg-white p-12 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
              কোনো হুমকি বা অস্থিতিশীল সতর্কবার্তা সক্রিয় নেই।
            </div>
          ) : (
            <>
              {/* Double Agent Alerts */}
              {alertsData.double_agents.length > 0 && (
                <div className="space-y-3">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                    <ShieldAlert className="h-4 w-4 text-red-500" />
                    <span>{t('intel.double_agent_title')}</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {alertsData.double_agents.map((da) => (
                      <div
                        key={da.key}
                        className="rounded-2xl border border-red-200/70 bg-red-50/20 p-4 dark:border-red-900/40 dark:bg-red-950/10 shadow-sm space-y-3"
                      >
                        <div className="flex items-center justify-between">
                          <span
                            className={`rounded-md px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                              da.severity === 'high'
                                ? 'bg-red-600 text-white'
                                : 'bg-amber-500 text-white'
                            }`}
                          >
                            {da.severity} SEVERITY
                          </span>
                          {da.is_owner_involved && (
                            <span className="rounded-md bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-blue-900/60 dark:text-blue-300">
                              অভ্যন্তরীণ বলয় জড়িত
                            </span>
                          )}
                        </div>

                        {/* Person X */}
                        <div className="flex items-center justify-between border-b border-red-100/50 pb-2 dark:border-red-950/50">
                          <div>
                            <span className="text-[10px] font-semibold text-slate-400">দ্বৈত আনুগত্যকারী (Person X):</span>
                            <div
                              onClick={() => navigate(`/persons/${da.person_x.id}`)}
                              className="font-bold text-slate-900 dark:text-white hover:text-blue-600 cursor-pointer text-sm"
                            >
                              {da.person_x.full_name}
                            </div>
                          </div>
                          <div className="text-right text-xs">
                            <span className="text-slate-400">ঝুঁকি স্কোর: </span>
                            <span className="font-bold text-red-600">{da.severity_score}</span>
                          </div>
                        </div>

                        {/* Opposing nodes A & B */}
                        <div className="grid grid-cols-2 gap-2 text-xs pt-1">
                          <div className="rounded-xl bg-white p-2.5 dark:bg-slate-900 border border-slate-100 dark:border-slate-800">
                            <div className="text-[10px] text-slate-400">পক্ষ ক:</div>
                            <div
                              onClick={() => navigate(`/persons/${da.person_a.id}`)}
                              className="font-semibold text-slate-900 dark:text-slate-200 cursor-pointer hover:underline truncate"
                            >
                              {da.person_a.full_name}
                            </div>
                            <div className="text-[10px] text-green-600 mt-1">সংযোগ শক্তি: {da.strength_a}</div>
                          </div>
                          <div className="rounded-xl bg-white p-2.5 dark:bg-slate-900 border border-slate-100 dark:border-slate-800">
                            <div className="text-[10px] text-slate-400">পক্ষ খ:</div>
                            <div
                              onClick={() => navigate(`/persons/${da.person_b.id}`)}
                              className="font-semibold text-slate-900 dark:text-slate-200 cursor-pointer hover:underline truncate"
                            >
                              {da.person_b.full_name}
                            </div>
                            <div className="text-[10px] text-green-600 mt-1">সংযোগ শক্তি: {da.strength_b}</div>
                          </div>
                        </div>

                        <div className="rounded-lg bg-red-100/60 dark:bg-red-950/50 p-2 text-center text-[11px] font-semibold text-red-800 dark:text-red-300">
                          পক্ষ ক ও খ এর মধ্যে সংঘাত তীব্রতা: {da.conflict_strength}/৫
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Opponent Risks */}
              {alertsData.opponent_risks.length > 0 && (
                <div className="space-y-3 pt-4">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                    <TrendingDown className="h-4 w-4 text-amber-500" />
                    <span>{t('intel.opponent_risk_title')}</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {alertsData.opponent_risks.map((op) => (
                      <div
                        key={op.key}
                        className="rounded-2xl border border-amber-200/70 bg-amber-50/20 p-4 dark:border-amber-900/40 dark:bg-amber-950/10 shadow-sm space-y-3"
                      >
                        <div className="flex items-center justify-between">
                          <div>
                            <span className="text-[10px] font-semibold text-slate-400">প্রতিপক্ষ:</span>
                            <div
                              onClick={() => navigate(`/persons/${op.opponent.id}`)}
                              className="font-bold text-slate-900 dark:text-white hover:text-blue-600 cursor-pointer text-sm"
                            >
                              {op.opponent.full_name}
                            </div>
                          </div>
                          <span className="rounded-md bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                            মোট ঝুঁকি: {op.total_risk}
                          </span>
                        </div>

                        <div className="space-y-1.5 pt-1">
                          <div className="text-[11px] font-semibold text-slate-600 dark:text-slate-400">
                            অভ্যন্তরীণ সংযোগকারী ({op.infiltrated_neighbors.length} জন):
                          </div>
                          {op.infiltrated_neighbors.map((nbr) => (
                            <div
                              key={nbr.person.id}
                              className="flex items-center justify-between rounded-xl bg-white px-3 py-1.5 text-xs dark:bg-slate-900 border border-slate-100 dark:border-slate-800"
                            >
                              <span
                                onClick={() => navigate(`/persons/${nbr.person.id}`)}
                                className="font-medium text-slate-800 dark:text-slate-200 hover:underline cursor-pointer"
                              >
                                {nbr.person.full_name}
                              </span>
                              <span className="text-[10px] text-slate-400">
                                ঘনিষ্ঠতা: {nbr.closeness} | অবদান: {nbr.contribution}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Auto-clusters */}
              {alertsData.auto_clusters.length > 0 && (
                <div className="space-y-3 pt-4">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                    <Users className="h-4 w-4 text-blue-500" />
                    <span>{t('intel.auto_clusters_title')}</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {alertsData.auto_clusters.map((ac) => (
                      <div
                        key={ac.key}
                        className="rounded-2xl border border-blue-200/70 bg-blue-50/20 p-4 dark:border-blue-900/40 dark:bg-blue-950/10 shadow-sm space-y-3"
                      >
                        <div className="flex items-center justify-between">
                          <h3 className="font-bold text-slate-900 dark:text-white text-sm">
                            {ac.suggested_name}
                          </h3>
                          <span className="rounded-md bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                            {ac.size} সদস্য
                          </span>
                        </div>

                        <div className="flex flex-wrap gap-1.5">
                          {ac.members.map((m) => (
                            <span
                              key={m.id}
                              onClick={() => navigate(`/persons/${m.id}`)}
                              className="rounded-lg bg-white px-2 py-1 text-[11px] font-medium text-slate-700 shadow-2xs hover:bg-slate-50 cursor-pointer dark:bg-slate-900 dark:text-slate-300"
                            >
                              {m.full_name}
                            </span>
                          ))}
                        </div>

                        <div className="flex items-center justify-between border-t border-blue-100 pt-3 dark:border-blue-900/30">
                          <span className="text-[11px] text-slate-500">
                            কভারেজ: {Math.round(ac.coverage_ratio * 100)}%
                          </span>
                          <button
                            type="button"
                            onClick={() => createGroupMutation.mutate(ac)}
                            disabled={createGroupMutation.isPending}
                            className="inline-flex items-center gap-1 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
                          >
                            <Plus className="h-3 w-3" />
                            <span>{t('intel.create_group')}</span>
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Tab 2: Stress Clusters */}
      {activeTab === 'stress' && (
        <div className="space-y-4">
          {isStressLoading ? (
            <div className="flex h-40 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-orange-600" />
            </div>
          ) : !stressData || stressData.total_clusters === 0 ? (
            <div className="rounded-3xl border border-slate-200 bg-white p-12 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
              কোনো সক্রিয় স্ট্রেস বা সংঘাতপূর্ণ ক্লাস্টার নেই।
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {stressData.clusters.map((sc) => (
                <div
                  key={sc.key}
                  className="rounded-2xl border border-orange-200/70 bg-orange-50/20 p-4 dark:border-orange-900/40 dark:bg-orange-950/10 shadow-sm space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-slate-900 dark:text-white text-sm">
                      সংঘাত ক্লাস্টার ({sc.size} জন সদস্য)
                    </span>
                    <span className="rounded-md bg-orange-100 px-2 py-0.5 text-[10px] font-bold text-orange-800 dark:bg-orange-950 dark:text-orange-300">
                      তীব্রতা স্কোর: {sc.severity}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs">
                    <div className="rounded-xl bg-white p-2 dark:bg-slate-900 border border-slate-100 dark:border-slate-800">
                      <div className="text-[10px] text-slate-400">{t('intel.urgent_notes')}</div>
                      <div className="font-bold text-red-600">{sc.urgent_unresolved_count}টি</div>
                    </div>
                    <div className="rounded-xl bg-white p-2 dark:bg-slate-900 border border-slate-100 dark:border-slate-800">
                      <div className="text-[10px] text-slate-400">{t('intel.negative_notes')}</div>
                      <div className="font-bold text-amber-600">{sc.negative_notes_count}টি</div>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <div className="text-[11px] font-semibold text-slate-500">জড়িত ব্যক্তিবর্গ:</div>
                    <div className="flex flex-wrap gap-1.5">
                      {sc.members.map((m) => (
                        <span
                          key={m.id}
                          onClick={() => navigate(`/persons/${m.id}`)}
                          className="rounded-lg bg-white px-2 py-1 text-[11px] font-medium text-slate-700 shadow-2xs hover:bg-slate-50 cursor-pointer dark:bg-slate-900 dark:text-slate-300"
                        >
                          {m.full_name}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Duplicate Merging */}
      {activeTab === 'duplicates' && (
        <div className="space-y-4">
          {isDupLoading ? (
            <div className="flex h-40 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
            </div>
          ) : !dupData || dupData.total === 0 ? (
            <div className="rounded-3xl border border-slate-200 bg-white p-12 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
              কোনো সম্ভাব্য দ্বৈত প্রোফাইল শনাক্ত হয়নি। ডাটাবেজ সুশৃঙ্খল রয়েছে।
            </div>
          ) : (
            <div className="space-y-3">
              {dupData.items.map((pair) => (
                <div
                  key={pair.key}
                  className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 transition"
                >
                  <div className="flex items-center gap-4">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-amber-500/10 text-amber-600 dark:bg-amber-500/20 dark:text-amber-400">
                      <Layers className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold text-slate-900 dark:text-white">
                          {pair.person_a.full_name}
                        </span>
                        <ArrowRight className="h-3 w-3 text-slate-400" />
                        <span className="font-bold text-slate-900 dark:text-white">
                          {pair.person_b.full_name}
                        </span>
                      </div>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {pair.reasons.map((r) => (
                          <span
                            key={r.code}
                            className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                          >
                            {r.label}
                          </span>
                        ))}
                        <span className="rounded-md bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                          ম্যাচ: {Math.round(pair.score * 100)}%
                        </span>
                      </div>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setSelectedPair(pair);
                      setIsMergeModalOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 self-start sm:self-center rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-slate-800 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100 transition"
                  >
                    <span>{t('intel.merge_button')}</span>
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 4: Time Patterns */}
      {activeTab === 'time' && (
        <div className="space-y-6">
          {isTimeLoading ? (
            <div className="flex h-40 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-purple-600" />
            </div>
          ) : !timeData ? (
            <div className="rounded-3xl border border-slate-200 bg-white p-12 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400">
              কোনো সময়ভিত্তিক কার্যকলাপের তথ্য পাওয়া যায়নি।
            </div>
          ) : (
            <>
              {/* Synchronous Activity Pairs */}
              <div className="space-y-3">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                  <Calendar className="h-4 w-4 text-purple-600" />
                  <span>{t('intel.sync_activity_title')}</span>
                </div>
                {timeData.sync_activity_pairs.length === 0 ? (
                  <div className="rounded-2xl border border-slate-200 bg-white p-6 text-center text-xs text-slate-400 dark:border-slate-800 dark:bg-slate-900">
                    কোনো সমকালীন কার্যকলাপের যোগসূত্র শনাক্ত হয়নি (ন্যূনতম ৪ দিন ও ৫০% সাদৃশ্য আবশ্যক)।
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {timeData.sync_activity_pairs.map((sp, idx) => (
                      <div
                        key={idx}
                        className="rounded-2xl border border-purple-200/70 bg-purple-50/20 p-4 dark:border-purple-900/40 dark:bg-purple-950/10 shadow-sm space-y-3"
                      >
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <span
                              onClick={() => navigate(`/persons/${sp.person_a.id}`)}
                              className="font-bold text-slate-900 dark:text-white hover:underline cursor-pointer text-sm"
                            >
                              {sp.person_a.full_name}
                            </span>
                            <span className="text-slate-400">&</span>
                            <span
                              onClick={() => navigate(`/persons/${sp.person_b.id}`)}
                              className="font-bold text-slate-900 dark:text-white hover:underline cursor-pointer text-sm"
                            >
                              {sp.person_b.full_name}
                            </span>
                          </div>
                          <span className="rounded-md bg-purple-100 px-2 py-0.5 text-[10px] font-bold text-purple-800 dark:bg-purple-950 dark:text-purple-300">
                            স্কোর: {sp.score}
                          </span>
                        </div>

                        <div className="flex items-center gap-4 text-xs text-slate-600 dark:text-slate-400">
                          <div>
                            সাদৃশ্য (Jaccard):{' '}
                            <span className="font-bold text-slate-900 dark:text-white">
                              {Math.round(sp.jaccard * 100)}%
                            </span>
                          </div>
                          <div>
                            যৌথ সক্রিয় দিন:{' '}
                            <span className="font-bold text-slate-900 dark:text-white">
                              {sp.shared_days_count} দিন
                            </span>
                          </div>
                        </div>

                        {sp.shared_dates.length > 0 && (
                          <div className="flex flex-wrap gap-1">
                            {sp.shared_dates.slice(0, 6).map((d) => (
                              <span
                                key={d}
                                className="rounded bg-white px-2 py-0.5 text-[10px] font-mono text-slate-600 border border-slate-100 dark:bg-slate-900 dark:text-slate-300 dark:border-slate-800"
                              >
                                {d}
                              </span>
                            ))}
                            {sp.shared_dates.length > 6 && (
                              <span className="text-[10px] text-slate-400 self-center">
                                +{sp.shared_dates.length - 6} আরও
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Individual Patterns */}
              {timeData.person_patterns.length > 0 && (
                <div className="space-y-3 pt-4">
                  <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                    <Clock className="h-4 w-4 text-slate-600" />
                    <span>ব্যক্তিভিত্তিক কার্যকলাপের চূড়া (Peak Activity)</span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    {timeData.person_patterns.map((pt) => (
                      <div
                        key={pt.person_id}
                        onClick={() => navigate(`/persons/${pt.person_id}`)}
                        className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm hover:border-slate-300 cursor-pointer dark:border-slate-800 dark:bg-slate-900 transition"
                      >
                        <div className="font-bold text-slate-900 dark:text-white text-sm">
                          {pt.person_name}
                        </div>
                        <div className="text-[11px] text-slate-400 mt-0.5">মোট নোট: {pt.total_notes}টি</div>
                        <div className="mt-3 space-y-1 text-xs">
                          <div className="flex justify-between">
                            <span className="text-slate-500">{t('intel.peak_month')}:</span>
                            <span className="font-semibold text-slate-800 dark:text-slate-200">
                              {pt.peak_month_name_bn || pt.peak_month_name || 'N/A'}
                            </span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-500">{t('intel.peak_weekday')}:</span>
                            <span className="font-semibold text-slate-800 dark:text-slate-200">
                              {pt.peak_weekday_name_bn || pt.peak_weekday_name || 'N/A'}
                            </span>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Merge Wizard Modal */}
      <MergeWizardModal
        isOpen={isMergeModalOpen}
        pair={selectedPair}
        onClose={() => setIsMergeModalOpen(false)}
        onMerged={() => {
          refetchDuplicates();
          refetchAlerts();
        }}
      />
    </div>
  );
}
