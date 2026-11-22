import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  Scale,
  TrendingUp,
  Coins,
  Users,
  ShieldAlert,
  Building2,
  ExternalLink,
  RefreshCw,
  CheckCircle2,
  Info,
} from 'lucide-react';
import clsx from 'clsx';
import {
  apiFetch,
  decisionApi,
  type AllianceSimulationResponse,
  type ConflictSimulationResponse,
  type FinancialRiskRadarResponse,
  type MediatorResponse,
  type PersonResponse,
} from '../api/client';

export function DecisionLabPage(): React.ReactElement {
  const { t } = useTranslation();
  const navigate = useNavigate();

  // Active Tab
  const [activeTab, setActiveTab] = useState<'conflict' | 'alliance' | 'financial' | 'mediators'>('conflict');

  // Shared Person Search State
  const [personQuery, setPersonQuery] = useState('');
  const [personCandidates, setPersonCandidates] = useState<PersonResponse[]>([]);
  const [selectedPerson, setSelectedPerson] = useState<PersonResponse | null>(null);
  const [isSearchingPerson, setIsSearchingPerson] = useState(false);

  // Mediators Second Person (for mediate mode)
  const [otherQuery, setOtherQuery] = useState('');
  const [otherCandidates, setOtherCandidates] = useState<PersonResponse[]>([]);
  const [selectedOther, setSelectedOther] = useState<PersonResponse | null>(null);
  const [isSearchingOther, setIsSearchingOther] = useState(false);
  const [mediatorMode, setMediatorMode] = useState<'request' | 'mediate'>('request');

  // Results State
  const [conflictResult, setConflictResult] = useState<ConflictSimulationResponse | null>(null);
  const [allianceResult, setAllianceResult] = useState<AllianceSimulationResponse | null>(null);
  const [financialResult, setFinancialResult] = useState<FinancialRiskRadarResponse | null>(null);
  const [mediatorResult, setMediatorResult] = useState<MediatorResponse | null>(null);

  // Loading & Error States
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Debounced search for Primary Person
  useEffect(() => {
    if (!personQuery.trim() || selectedPerson) {
      setPersonCandidates([]);
      return;
    }
    const timer = setTimeout(() => {
      setIsSearchingPerson(true);
      apiFetch<{ items: PersonResponse[] }>(
        `/api/v1/persons?q=${encodeURIComponent(personQuery)}&limit=5`
      )
        .then((res) => setPersonCandidates(res.items || []))
        .catch(() => setPersonCandidates([]))
        .finally(() => setIsSearchingPerson(false));
    }, 250);
    return () => clearTimeout(timer);
  }, [personQuery, selectedPerson]);

  // Debounced search for Second Person (Mediate mode)
  useEffect(() => {
    if (!otherQuery.trim() || selectedOther) {
      setOtherCandidates([]);
      return;
    }
    const timer = setTimeout(() => {
      setIsSearchingOther(true);
      apiFetch<{ items: PersonResponse[] }>(
        `/api/v1/persons?q=${encodeURIComponent(otherQuery)}&limit=5`
      )
        .then((res) => setOtherCandidates(res.items || []))
        .catch(() => setOtherCandidates([]))
        .finally(() => setIsSearchingOther(false));
    }, 250);
    return () => clearTimeout(timer);
  }, [otherQuery, selectedOther]);

  // Auto-fetch financial radar when switching to financial tab
  useEffect(() => {
    if (activeTab === 'financial' && !financialResult && !loading) {
      loadFinancialRadar();
    }
  }, [activeTab]);

  const loadFinancialRadar = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await decisionApi.getFinancialRadar();
      setFinancialResult(res);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to load financial risk radar');
    } finally {
      setLoading(false);
    }
  };

  const handleRunConflict = async () => {
    if (!selectedPerson) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await decisionApi.simulateConflict(selectedPerson.id);
      setConflictResult(res);
    } catch (err: any) {
      setErrorMsg(err.message || 'Conflict simulation failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRunAlliance = async () => {
    if (!selectedPerson) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await decisionApi.simulateAlliance(selectedPerson.id);
      setAllianceResult(res);
    } catch (err: any) {
      setErrorMsg(err.message || 'Alliance simulation failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRunMediators = async () => {
    if (!selectedPerson) return;
    if (mediatorMode === 'mediate' && !selectedOther) {
      setErrorMsg('Please select the other party to resolve conflict');
      return;
    }
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await decisionApi.findMediators(
        mediatorMode,
        selectedPerson.id,
        selectedOther?.id
      );
      setMediatorResult(res);
    } catch (err: any) {
      setErrorMsg(err.message || 'Mediator finder failed');
    } finally {
      setLoading(false);
    }
  };

  const handleSpotlight = (centerId: string, highlightIds: string[]) => {
    const ids = Array.from(new Set([centerId, ...highlightIds])).join(',');
    navigate(`/graph?center=${centerId}&highlight=${encodeURIComponent(ids)}`);
  };

  return (
    <div className="space-y-6">
      {/* Header & Prominent Disclaimer */}
      <div>
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Scale className="h-7 w-7 text-indigo-600 dark:text-indigo-400" />
              {t('decision.title')}
            </h1>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              {t('decision.subtitle')}
            </p>
          </div>
          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 border border-amber-300 dark:border-amber-800/60 shadow-sm self-start sm:self-auto">
            <Info className="h-4 w-4" />
            <span>{t('decision.estimate_badge')}</span>
          </div>
        </div>

        {/* Global Estimate Alert Banner */}
        <div className="mt-4 p-3.5 rounded-xl border border-amber-200 bg-amber-50/70 dark:border-amber-900/40 dark:bg-amber-950/20 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2.5">
          <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400 flex-shrink-0 mt-0.5" />
          <p className="leading-relaxed">{t('decision.disclaimer')}</p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200 dark:border-slate-800 space-x-1 sm:space-x-4 overflow-x-auto">
        <button
          onClick={() => {
            setActiveTab('conflict');
            setErrorMsg(null);
          }}
          className={clsx(
            'flex items-center gap-2 pb-3 px-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap',
            activeTab === 'conflict'
              ? 'border-red-600 text-red-600 dark:border-red-400 dark:text-red-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200'
          )}
        >
          <ShieldAlert className="h-4 w-4" />
          {t('decision.tabs.conflict')}
        </button>

        <button
          onClick={() => {
            setActiveTab('alliance');
            setErrorMsg(null);
          }}
          className={clsx(
            'flex items-center gap-2 pb-3 px-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap',
            activeTab === 'alliance'
              ? 'border-indigo-600 text-indigo-600 dark:border-indigo-400 dark:text-indigo-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200'
          )}
        >
          <TrendingUp className="h-4 w-4" />
          {t('decision.tabs.alliance')}
        </button>

        <button
          onClick={() => {
            setActiveTab('financial');
            setErrorMsg(null);
          }}
          className={clsx(
            'flex items-center gap-2 pb-3 px-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap',
            activeTab === 'financial'
              ? 'border-emerald-600 text-emerald-600 dark:border-emerald-400 dark:text-emerald-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200'
          )}
        >
          <Coins className="h-4 w-4" />
          {t('decision.tabs.financial')}
        </button>

        <button
          onClick={() => {
            setActiveTab('mediators');
            setErrorMsg(null);
          }}
          className={clsx(
            'flex items-center gap-2 pb-3 px-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap',
            activeTab === 'mediators'
              ? 'border-purple-600 text-purple-600 dark:border-purple-400 dark:text-purple-400'
              : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200'
          )}
        >
          <Users className="h-4 w-4" />
          {t('decision.tabs.mediators')}
        </button>
      </div>

      {/* Error alert if any */}
      {errorMsg && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 text-sm text-red-700 dark:bg-red-950/40 dark:border-red-900/50 dark:text-red-300">
          {errorMsg}
        </div>
      )}

      {/* ========================================================================= */}
      {/* 1. CONFLICT RIPPLE PANEL */}
      {/* ========================================================================= */}
      {activeTab === 'conflict' && (
        <div className="space-y-6">
          {/* Target Selector */}
          <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              {t('decision.conflict.select_target')}
            </h2>
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <input
                  type="text"
                  placeholder="ব্যক্তির নাম দিয়ে খুঁজুন..."
                  value={selectedPerson ? selectedPerson.full_name : personQuery}
                  onChange={(e) => {
                    setPersonQuery(e.target.value);
                    if (selectedPerson) setSelectedPerson(null);
                  }}
                  className="w-full px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-red-500"
                />
                {isSearchingPerson && (
                  <RefreshCw className="absolute right-3.5 top-3 h-4 w-4 animate-spin text-slate-400" />
                )}

                {/* Candidate Dropdown */}
                {personCandidates.length > 0 && !selectedPerson && (
                  <div className="absolute z-20 mt-1 w-full rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-lg max-h-56 overflow-y-auto">
                    {personCandidates.map((p) => (
                      <div
                        key={p.id}
                        onClick={() => {
                          setSelectedPerson(p);
                          setPersonCandidates([]);
                        }}
                        className="px-4 py-2.5 text-sm hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer flex justify-between items-center"
                      >
                        <span className="font-medium text-slate-900 dark:text-white">
                          {p.full_name}
                        </span>
                        {p.occupation && (
                          <span className="text-xs text-slate-400">{p.occupation}</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <button
                disabled={!selectedPerson || loading}
                onClick={handleRunConflict}
                className="px-6 py-2.5 rounded-xl text-sm font-semibold text-white bg-red-600 hover:bg-red-700 disabled:opacity-50 transition-colors shadow-sm flex items-center justify-center gap-2"
              >
                {loading && <RefreshCw className="h-4 w-4 animate-spin" />}
                {t('decision.conflict.simulate_btn')}
              </button>
            </div>
          </div>

          {/* Results Display */}
          {conflictResult && (
            <div className="space-y-6">
              {/* Summary & Spotlight Action Card */}
              <div className="p-5 rounded-2xl border border-red-200 bg-red-50/50 dark:border-red-950/60 dark:bg-red-950/20 shadow-sm flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">
                      {conflictResult.target.full_name} — সংঘাত প্রভাব বিশ্লেষণ
                    </h3>
                    <span className="px-2 py-0.5 rounded text-xs font-semibold bg-red-100 text-red-800 dark:bg-red-900/60 dark:text-red-200">
                      আনুমানিক সিমুলেশন
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm text-slate-700 dark:text-slate-300">
                    {conflictResult.summary_bn || conflictResult.summary_en}
                  </p>
                </div>
                <button
                  onClick={() =>
                    handleSpotlight(
                      conflictResult.target.id,
                      conflictResult.highlight_node_ids
                    )
                  }
                  className="px-4 py-2 rounded-xl text-xs font-semibold bg-white dark:bg-slate-900 border border-red-300 dark:border-red-800 text-red-700 dark:text-red-300 hover:bg-red-50 dark:hover:bg-red-950/40 shadow-sm flex items-center gap-1.5 whitespace-nowrap"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  {t('decision.conflict.spotlight_btn')}
                </button>
              </div>

              {/* Grid: Retaliation Risk & Institutional Exposure */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Retaliation Risk Meter */}
                <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                  <div className="flex justify-between items-center">
                    <h4 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                      <ShieldAlert className="h-4 w-4 text-red-500" />
                      {t('decision.conflict.retaliation_title')}
                    </h4>
                    <span
                      className={clsx(
                        'px-2.5 py-0.5 rounded-full text-xs font-bold uppercase',
                        conflictResult.retaliation_risk.label === 'high'
                          ? 'bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300'
                          : conflictResult.retaliation_risk.label === 'medium'
                          ? 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300'
                          : 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                      )}
                    >
                      {conflictResult.retaliation_risk.label} ({conflictResult.retaliation_risk.score}%)
                    </span>
                  </div>

                  {/* Progress bar */}
                  <div className="w-full bg-slate-100 dark:bg-slate-800 rounded-full h-3 overflow-hidden">
                    <div
                      className={clsx(
                        'h-full rounded-full transition-all duration-500',
                        conflictResult.retaliation_risk.score > 66
                          ? 'bg-red-500'
                          : conflictResult.retaliation_risk.score > 33
                          ? 'bg-amber-500'
                          : 'bg-emerald-500'
                      )}
                      style={{ width: `${Math.min(100, conflictResult.retaliation_risk.score)}%` }}
                    />
                  </div>

                  <div className="text-xs text-slate-600 dark:text-slate-400 space-y-1.5 pt-1">
                    <p>{conflictResult.retaliation_risk.explanation}</p>
                    {conflictResult.retaliation_risk.payable_amount > 0 && (
                      <p className="font-medium text-amber-600 dark:text-amber-400">
                        • টার্গেটের কাছে মালিকের বকেয়া দেনা: {conflictResult.retaliation_risk.payable_amount.toLocaleString()} ৳
                      </p>
                    )}
                    {conflictResult.retaliation_risk.holds_power_over_circle && (
                      <p className="font-medium text-red-600 dark:text-red-400">
                        • সতর্কবার্তা: টার্গেট মালিকের ঘনিষ্ঠ কারও উপর ক্ষমতাকাঠামো (Boss/Patron) ধারণ করে।
                      </p>
                    )}
                  </div>
                </div>

                {/* Institutional Exposure */}
                <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                  <div className="flex justify-between items-center">
                    <h4 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                      <Building2 className="h-4 w-4 text-indigo-500" />
                      {t('decision.conflict.exposure_title')}
                    </h4>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-indigo-100 text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300">
                      স্কোর: {conflictResult.exposure_score}
                    </span>
                  </div>

                  {conflictResult.institutional_exposure.length === 0 ? (
                    <p className="text-xs text-slate-400 italic">কোনো প্রাতিষ্ঠানিক ওভারল্যাপ নেই।</p>
                  ) : (
                    <div className="space-y-3">
                      {conflictResult.institutional_exposure.map((inst) => (
                        <div
                          key={inst.institution_id}
                          className="p-3 rounded-xl border border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-slate-800/60 text-xs space-y-1.5"
                        >
                          <div className="flex justify-between font-medium text-slate-900 dark:text-white">
                            <span>{inst.institution_name}</span>
                            {inst.is_owner_linked && (
                              <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300 text-[10px]">
                                মালিক সংশ্লিষ্ট
                              </span>
                            )}
                          </div>
                          <div className="flex flex-wrap gap-1">
                            {inst.owner_circle_members.map((m) => (
                              <span
                                key={m.id}
                                className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-600 text-[11px]"
                              >
                                {m.full_name}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Crossfire List */}
              <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                <div className="flex justify-between items-center">
                  <h4 className="text-sm font-semibold text-slate-900 dark:text-white">
                    {t('decision.conflict.crossfire_title')} ({conflictResult.crossfire_list.length} জন)
                  </h4>
                  <span className="text-xs text-slate-400">স্কোর &gt; ০.০৫ ফিল্টার্ড</span>
                </div>

                {conflictResult.crossfire_list.length === 0 ? (
                  <p className="text-xs text-slate-400 italic">ক্রসবহ্নি বলয়ে কোনো ব্যক্তি নেই।</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                        <tr>
                          <th className="pb-2 font-medium">ব্যক্তি</th>
                          <th className="pb-2 font-medium">সম্পর্ক ক্যাটাগরি</th>
                          <th className="pb-2 font-medium">মালিকের ঘনিষ্ঠতা</th>
                          <th className="pb-2 font-medium">টার্গেটের সাথে টাই</th>
                          <th className="pb-2 font-medium">ক্রসবহ্নি স্কোর</th>
                          <th className="pb-2 font-medium">বিবরণ</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {conflictResult.crossfire_list.map((cf) => (
                          <tr key={cf.person.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                            <td className="py-2.5 font-medium text-slate-900 dark:text-white">
                              {cf.person.full_name}
                            </td>
                            <td className="py-2.5">
                              <span
                                className={clsx(
                                  'px-2 py-0.5 rounded text-[11px] font-semibold',
                                  cf.relationship_category === 'family'
                                    ? 'bg-purple-100 text-purple-700 dark:bg-purple-950 dark:text-purple-300'
                                    : cf.relationship_category === 'friend'
                                    ? 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300'
                                    : cf.relationship_category === 'business_partner'
                                    ? 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300'
                                    : 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300'
                                )}
                              >
                                {cf.relationship_category}
                              </span>
                            </td>
                            <td className="py-2.5">{Math.round(cf.closeness * 100)}%</td>
                            <td className="py-2.5">{Math.round(cf.tie_to_target * 100)}%</td>
                            <td className="py-2.5 font-bold text-red-600 dark:text-red-400">
                              {cf.crossfire_score}
                            </td>
                            <td className="py-2.5 text-slate-500 dark:text-slate-400">{cf.reason}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Silver Lining (Enemy of enemy) */}
              {conflictResult.silver_lining.length > 0 && (
                <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                  <h4 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                    {t('decision.conflict.silver_lining_title')} ({conflictResult.silver_lining.length} জন)
                  </h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {conflictResult.silver_lining.map((sl) => (
                      <div
                        key={sl.person.id}
                        className="p-3.5 rounded-xl border border-emerald-100 bg-emerald-50/40 dark:border-emerald-950 dark:bg-emerald-950/20 text-xs space-y-1"
                      >
                        <div className="font-semibold text-slate-900 dark:text-white flex justify-between">
                          <span>{sl.person.full_name}</span>
                          <span className="text-emerald-700 dark:text-emerald-300 font-bold">
                            দ্বন্দ্ব তীব্রতা {sl.conflict_strength_with_target}/৫
                          </span>
                        </div>
                        <p className="text-slate-600 dark:text-slate-400">{sl.reason}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* 2. ALLIANCE & DEAL RIPPLE PANEL */}
      {/* ========================================================================= */}
      {activeTab === 'alliance' && (
        <div className="space-y-6">
          {/* Target Selector */}
          <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              {t('decision.alliance.select_target')}
            </h2>
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="relative flex-1">
                <input
                  type="text"
                  placeholder="অংশীদারের নাম দিয়ে খুঁজুন..."
                  value={selectedPerson ? selectedPerson.full_name : personQuery}
                  onChange={(e) => {
                    setPersonQuery(e.target.value);
                    if (selectedPerson) setSelectedPerson(null);
                  }}
                  className="w-full px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
                {isSearchingPerson && (
                  <RefreshCw className="absolute right-3.5 top-3 h-4 w-4 animate-spin text-slate-400" />
                )}

                {personCandidates.length > 0 && !selectedPerson && (
                  <div className="absolute z-20 mt-1 w-full rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-lg max-h-56 overflow-y-auto">
                    {personCandidates.map((p) => (
                      <div
                        key={p.id}
                        onClick={() => {
                          setSelectedPerson(p);
                          setPersonCandidates([]);
                        }}
                        className="px-4 py-2.5 text-sm hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer flex justify-between items-center"
                      >
                        <span className="font-medium text-slate-900 dark:text-white">
                          {p.full_name}
                        </span>
                        {p.occupation && (
                          <span className="text-xs text-slate-400">{p.occupation}</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <button
                disabled={!selectedPerson || loading}
                onClick={handleRunAlliance}
                className="px-6 py-2.5 rounded-xl text-sm font-semibold text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 transition-colors shadow-sm flex items-center justify-center gap-2"
              >
                {loading && <RefreshCw className="h-4 w-4 animate-spin" />}
                {t('decision.alliance.simulate_btn')}
              </button>
            </div>
          </div>

          {/* Alliance Results */}
          {allianceResult && (
            <div className="space-y-6">
              {/* Summary Card with Net Indicator */}
              <div className="p-5 rounded-2xl border border-indigo-200 bg-indigo-50/50 dark:border-indigo-950/60 dark:bg-indigo-950/20 shadow-sm flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">
                      {allianceResult.target.full_name} — জোট ও চুক্তি প্রভাব বিশ্লেষণ
                    </h3>
                    <span className="px-2 py-0.5 rounded text-xs font-semibold bg-indigo-100 text-indigo-800 dark:bg-indigo-900/60 dark:text-indigo-200">
                      আনুমানিক সিমুলেশন
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm text-slate-700 dark:text-slate-300">
                    {allianceResult.summary_bn || allianceResult.summary_en}
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <div className="text-right">
                    <div className="text-xs text-slate-400 uppercase tracking-wide">
                      {t('decision.alliance.net_title')}
                    </div>
                    <div
                      className={clsx(
                        'text-xl font-extrabold',
                        allianceResult.net_normalized > 0
                          ? 'text-emerald-600 dark:text-emerald-400'
                          : 'text-rose-600 dark:text-rose-400'
                      )}
                    >
                      {allianceResult.net_normalized > 0 ? '+' : ''}
                      {allianceResult.net_normalized}
                    </div>
                    <div className="text-[10px] text-slate-400 italic">
                      ({allianceResult.net_label})
                    </div>
                  </div>

                  <button
                    onClick={() =>
                      handleSpotlight(
                        allianceResult.target.id,
                        allianceResult.highlight_node_ids
                      )
                    }
                    className="px-4 py-2 rounded-xl text-xs font-semibold bg-white dark:bg-slate-900 border border-indigo-300 dark:border-indigo-800 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-50 dark:hover:bg-indigo-950/40 shadow-sm flex items-center gap-1.5 whitespace-nowrap"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    {t('decision.conflict.spotlight_btn')}
                  </button>
                </div>
              </div>

              {/* Grid: Gains vs Hidden Losses */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Gains */}
                <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                  <div className="flex justify-between items-center">
                    <h4 className="text-sm font-semibold text-emerald-700 dark:text-emerald-400 flex items-center gap-2">
                      <TrendingUp className="h-4 w-4" />
                      {t('decision.alliance.gains_title')}
                    </h4>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                      মোট লাভ: {allianceResult.gain_sum}
                    </span>
                  </div>

                  {allianceResult.gains.length === 0 ? (
                    <p className="text-xs text-slate-400 italic">নতুন নেটওয়ার্ক সংযোগ শনাক্ত হয়নি।</p>
                  ) : (
                    <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                      {allianceResult.gains.map((g) => (
                        <div
                          key={g.person.id}
                          className="p-3 rounded-xl border border-slate-100 bg-slate-50 dark:border-slate-800 dark:bg-slate-800/60 text-xs space-y-1"
                        >
                          <div className="flex justify-between items-center font-medium text-slate-900 dark:text-white">
                            <span>{g.person.full_name}</span>
                            <div className="flex items-center gap-1.5">
                              {g.has_business_power_edge && (
                                <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300 text-[10px]">
                                  1.2x বিজ/পাওয়ার
                                </span>
                              )}
                              <span className="font-bold text-emerald-600 dark:text-emerald-400">
                                +{g.gain_score}
                              </span>
                            </div>
                          </div>
                          <p className="text-slate-500 dark:text-slate-400">{g.reason}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Hidden Losses */}
                <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                  <div className="flex justify-between items-center">
                    <h4 className="text-sm font-semibold text-rose-700 dark:text-rose-400 flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4" />
                      {t('decision.alliance.losses_title')}
                    </h4>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300">
                      মোট ক্ষতি: {allianceResult.loss_sum}
                    </span>
                  </div>

                  {allianceResult.losses.length === 0 ? (
                    <p className="text-xs text-slate-400 italic">মালিকের বলয়ে কোনো দ্বন্দ্ব বা টানাপোড়েন নেই।</p>
                  ) : (
                    <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                      {allianceResult.losses.map((l, idx) => (
                        <div
                          key={idx}
                          className="p-3 rounded-xl border border-rose-100 bg-rose-50/40 dark:border-rose-950/40 dark:bg-rose-950/20 text-xs space-y-1"
                        >
                          <div className="flex justify-between items-center font-medium text-slate-900 dark:text-white">
                            <span>
                              {l.person.full_name}{' '}
                              <span className="text-slate-400">vs</span>{' '}
                              {l.target_conflict_person.full_name}
                            </span>
                            <span className="font-bold text-rose-600 dark:text-rose-400">
                              -{l.loss_score}
                            </span>
                          </div>
                          <p className="text-slate-600 dark:text-slate-400">{l.reason}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* 3. FINANCIAL RISK RADAR PANEL */}
      {/* ========================================================================= */}
      {activeTab === 'financial' && (
        <div className="space-y-6">
          <div className="flex justify-between items-center">
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              {t('decision.tabs.financial')}
            </h2>
            <button
              onClick={loadFinancialRadar}
              disabled={loading}
              className="px-3.5 py-1.5 rounded-xl text-xs font-medium border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors flex items-center gap-1.5"
            >
              <RefreshCw className={clsx('h-3.5 w-3.5', loading && 'animate-spin')} />
              রিফ্রেশ করুন
            </button>
          </div>

          {financialResult && (
            <div className="space-y-6">
              {/* Overview Metrics Cards */}
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="p-4 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm">
                  <div className="text-xs text-slate-400">{t('decision.financial.receivables')}</div>
                  <div className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                    {financialResult.receivable_total.toLocaleString()} ৳
                  </div>
                </div>

                <div className="p-4 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm">
                  <div className="text-xs text-slate-400">{t('decision.financial.payables')}</div>
                  <div className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                    {financialResult.payable_total.toLocaleString()} ৳
                  </div>
                </div>

                <div className="p-4 rounded-2xl border border-rose-200 bg-rose-50/50 dark:border-rose-950 dark:bg-rose-950/20 shadow-sm">
                  <div className="text-xs text-rose-600 dark:text-rose-400">
                    {t('decision.financial.overdue')}
                  </div>
                  <div className="mt-1 text-xl font-bold text-rose-700 dark:text-rose-300">
                    {financialResult.overdue_receivable.toLocaleString()} ৳
                  </div>
                </div>

                <div className="p-4 rounded-2xl border border-amber-200 bg-amber-50/50 dark:border-amber-950 dark:bg-amber-950/20 shadow-sm">
                  <div className="text-xs text-amber-600 dark:text-amber-400">
                    {t('decision.financial.expected_loss')}
                  </div>
                  <div className="mt-1 text-xl font-bold text-amber-700 dark:text-amber-300">
                    {financialResult.total_expected_loss.toLocaleString()} ৳
                  </div>
                </div>
              </div>

              {/* Debtors Risk Table */}
              <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                <h4 className="text-sm font-semibold text-slate-900 dark:text-white">
                  {t('decision.financial.debtors_title')} ({financialResult.debtors.length} জন)
                </h4>

                {financialResult.debtors.length === 0 ? (
                  <p className="text-xs text-slate-400 italic">কোনো সক্রিয় দেনাদার নেই।</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-400">
                        <tr>
                          <th className="pb-2 font-medium">দেনাদার</th>
                          <th className="pb-2 font-medium">মোট বকেয়া</th>
                          <th className="pb-2 font-medium">মেয়াদোত্তীর্ণ</th>
                          <th className="pb-2 font-medium">নির্ভরযোগ্যতা</th>
                          <th className="pb-2 font-medium">ডিফল্ট ঝুঁকি</th>
                          <th className="pb-2 font-medium">শৃঙ্খল প্রভাব</th>
                          <th className="pb-2 font-medium">প্রত্যাশিত ক্ষতি</th>
                          <th className="pb-2 font-medium">বিবরণ</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {financialResult.debtors.map((d) => (
                          <tr key={d.person.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                            <td className="py-2.5 font-medium text-slate-900 dark:text-white">
                              {d.person.full_name}
                            </td>
                            <td className="py-2.5">{d.amount_owed.toLocaleString()} ৳</td>
                            <td className="py-2.5 text-rose-600 dark:text-rose-400">
                              {d.overdue_amount > 0
                                ? `${d.overdue_amount.toLocaleString()} ৳ (${Math.round(d.overdue_ratio * 100)}%)`
                                : '—'}
                            </td>
                            <td className="py-2.5">{Math.round(d.reliability_score * 100)}%</td>
                            <td className="py-2.5">{Math.round(d.p_default * 100)}%</td>
                            <td className="py-2.5 font-bold text-amber-600 dark:text-amber-400">
                              {Math.round(d.p_chain * 100)}%
                              {d.chain_debtors.length > 0 && (
                                <span className="block text-[10px] text-slate-400">
                                  {d.chain_debtors.length} জন সহ-দেনাদার
                                </span>
                              )}
                            </td>
                            <td className="py-2.5 font-bold text-slate-900 dark:text-white">
                              {d.expected_loss.toLocaleString()} ৳
                            </td>
                            <td className="py-2.5 text-slate-500 dark:text-slate-400">{d.reason}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Payables Due Soon */}
              {financialResult.payables_due_soon.length > 0 && (
                <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
                  <h4 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
                    <Coins className="h-4 w-4 text-amber-500" />
                    {t('decision.financial.payables_title')} ({financialResult.payables_due_soon.length}টি)
                  </h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                    {financialResult.payables_due_soon.map((p) => (
                      <div
                        key={p.note_id}
                        className={clsx(
                          'p-3.5 rounded-xl border text-xs space-y-1.5',
                          p.is_overdue
                            ? 'border-red-200 bg-red-50/50 dark:border-red-950 dark:bg-red-950/20'
                            : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
                        )}
                      >
                        <div className="flex justify-between items-center font-semibold text-slate-900 dark:text-white">
                          <span>{p.person?.full_name || p.institution_name || 'পাওনাদার'}</span>
                          <span className="text-rose-600 dark:text-rose-400">
                            {p.amount.toLocaleString()} ৳
                          </span>
                        </div>
                        <p className="text-slate-500 dark:text-slate-400 line-clamp-1">
                          {p.body_snippet}
                        </p>
                        <div className="flex justify-between items-center text-[11px] pt-1">
                          <span className="text-slate-400">তারিখ: {p.due_date || 'অনির্দিষ্ট'}</span>
                          {p.is_overdue ? (
                            <span className="px-1.5 py-0.5 rounded bg-red-100 text-red-700 dark:bg-red-950 dark:text-red-300 font-bold">
                              মেয়াদোত্তীর্ণ
                            </span>
                          ) : (
                            <span className="text-slate-500">
                              {p.days_left !== null ? `${p.days_left} দিন বাকি` : 'জরুরি'}
                            </span>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* 4. MEDIATOR FINDER PANEL */}
      {/* ========================================================================= */}
      {activeTab === 'mediators' && (
        <div className="space-y-6">
          {/* Controls: Mode Switch & Target Selector */}
          <div className="p-5 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-4">
            {/* Mode Switcher */}
            <div className="flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1 w-full sm:w-80">
              <button
                type="button"
                onClick={() => setMediatorMode('request')}
                className={clsx(
                  'flex-1 py-1.5 text-xs font-semibold rounded-lg transition-colors',
                  mediatorMode === 'request'
                    ? 'bg-white dark:bg-slate-900 text-purple-700 dark:text-purple-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400'
                )}
              >
                {t('decision.mediators.mode_request')}
              </button>
              <button
                type="button"
                onClick={() => setMediatorMode('mediate')}
                className={clsx(
                  'flex-1 py-1.5 text-xs font-semibold rounded-lg transition-colors',
                  mediatorMode === 'mediate'
                    ? 'bg-white dark:bg-slate-900 text-purple-700 dark:text-purple-300 shadow-sm'
                    : 'text-slate-600 dark:text-slate-400'
                )}
              >
                {t('decision.mediators.mode_mediate')}
              </button>
            </div>

            {/* Inputs Grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* Primary Target */}
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-slate-700 dark:text-slate-300">
                  {t('decision.mediators.target_label')}
                </label>
                <div className="relative">
                  <input
                    type="text"
                    placeholder="টার্গেট নির্বাচন করুন..."
                    value={selectedPerson ? selectedPerson.full_name : personQuery}
                    onChange={(e) => {
                      setPersonQuery(e.target.value);
                      if (selectedPerson) setSelectedPerson(null);
                    }}
                    className="w-full px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-500"
                  />
                  {personCandidates.length > 0 && !selectedPerson && (
                    <div className="absolute z-20 mt-1 w-full rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-lg max-h-56 overflow-y-auto">
                      {personCandidates.map((p) => (
                        <div
                          key={p.id}
                          onClick={() => {
                            setSelectedPerson(p);
                            setPersonCandidates([]);
                          }}
                          className="px-4 py-2.5 text-sm hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer flex justify-between items-center"
                        >
                          <span className="font-medium text-slate-900 dark:text-white">
                            {p.full_name}
                          </span>
                          {p.occupation && (
                            <span className="text-xs text-slate-400">{p.occupation}</span>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Other Party (Only for mediate mode) */}
              {mediatorMode === 'mediate' && (
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-slate-700 dark:text-slate-300">
                    {t('decision.mediators.other_label')}
                  </label>
                  <div className="relative">
                    <input
                      type="text"
                      placeholder="প্রতিপক্ষ ব্যক্তি নির্বাচন করুন..."
                      value={selectedOther ? selectedOther.full_name : otherQuery}
                      onChange={(e) => {
                        setOtherQuery(e.target.value);
                        if (selectedOther) setSelectedOther(null);
                      }}
                      className="w-full px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                    {isSearchingOther && (
                      <RefreshCw className="absolute right-3.5 top-3 h-4 w-4 animate-spin text-slate-400" />
                    )}
                    {otherCandidates.length > 0 && !selectedOther && (
                      <div className="absolute z-20 mt-1 w-full rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-lg max-h-56 overflow-y-auto">
                        {otherCandidates.map((p) => (
                          <div
                            key={p.id}
                            onClick={() => {
                              setSelectedOther(p);
                              setOtherCandidates([]);
                            }}
                            className="px-4 py-2.5 text-sm hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer flex justify-between items-center"
                          >
                            <span className="font-medium text-slate-900 dark:text-white">
                              {p.full_name}
                            </span>
                            {p.occupation && (
                              <span className="text-xs text-slate-400">{p.occupation}</span>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>

            <button
              disabled={!selectedPerson || (mediatorMode === 'mediate' && !selectedOther) || loading}
              onClick={handleRunMediators}
              className="px-6 py-2.5 rounded-xl text-sm font-semibold text-white bg-purple-600 hover:bg-purple-700 disabled:opacity-50 transition-colors shadow-sm flex items-center justify-center gap-2"
            >
              {loading && <RefreshCw className="h-4 w-4 animate-spin" />}
              {t('decision.mediators.find_btn')}
            </button>
          </div>

          {/* Mediators Results */}
          {mediatorResult && (
            <div className="space-y-6">
              {/* Summary Card */}
              <div className="p-5 rounded-2xl border border-purple-200 bg-purple-50/50 dark:border-purple-950/60 dark:bg-purple-950/20 shadow-sm flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">
                      {mediatorResult.target.full_name}
                      {mediatorResult.other && ` ও ${mediatorResult.other.full_name}`} — সমন্বয়কারী বিশ্লেষণ
                    </h3>
                    <span className="px-2 py-0.5 rounded text-xs font-semibold bg-purple-100 text-purple-800 dark:bg-purple-900/60 dark:text-purple-200">
                      আনুমানিক সিমুলেশন
                    </span>
                  </div>
                  <p className="mt-1.5 text-sm text-slate-700 dark:text-slate-300">
                    {mediatorResult.summary_bn || mediatorResult.summary_en}
                  </p>
                </div>
                {mediatorResult.excluded_count > 0 && (
                  <span className="px-3 py-1 rounded-full text-xs font-semibold bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300 border border-rose-200 dark:border-rose-800">
                    {mediatorResult.excluded_count} {t('decision.mediators.excluded_badge')}
                  </span>
                )}
              </div>

              {/* Ranked Candidates */}
              <div className="space-y-3">
                <h4 className="text-sm font-semibold text-slate-900 dark:text-white">
                  {t('decision.mediators.top_mediators')} ({mediatorResult.candidates.length} জন)
                </h4>

                {mediatorResult.candidates.length === 0 ? (
                  <p className="text-xs text-slate-400 italic">কোনো উপযুক্ত মধ্যস্থতাকারী পাওয়া যায়নি।</p>
                ) : (
                  <div className="space-y-3">
                    {mediatorResult.candidates.map((cand) => (
                      <div
                        key={cand.person.id}
                        className="p-4 rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900 shadow-sm space-y-2.5"
                      >
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <div className="flex items-center gap-2.5">
                            <span className="flex items-center justify-center h-6 w-6 rounded-full bg-purple-100 text-purple-800 dark:bg-purple-950 dark:text-purple-300 text-xs font-extrabold">
                              #{cand.rank}
                            </span>
                            <span className="font-bold text-sm text-slate-900 dark:text-white">
                              {cand.person.full_name}
                            </span>
                            {cand.person.occupation && (
                              <span className="text-xs text-slate-400">({cand.person.occupation})</span>
                            )}
                          </div>
                          <span className="text-xs font-bold text-purple-600 dark:text-purple-400">
                            স্কোর: {cand.score}
                          </span>
                        </div>

                        {/* Recommended approach badge */}
                        <div className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 text-xs font-medium text-slate-700 dark:text-slate-300 flex items-center gap-2">
                          <CheckCircle2 className="h-4 w-4 text-purple-600 dark:text-purple-400 flex-shrink-0" />
                          <span>{cand.recommended_approach}</span>
                        </div>

                        {/* Metrics chips */}
                        <div className="flex flex-wrap gap-2 text-xs">
                          <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                            ঘনিষ্ঠতা: {Math.round(cand.closeness_to_owner * 100)}%
                          </span>
                          <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                            টার্গেট টাই: {Math.round(cand.tie_to_target * 100)}%
                          </span>
                          {cand.tie_to_other !== null && cand.tie_to_other !== undefined && (
                            <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                              প্রতিপক্ষ টাই: {Math.round(cand.tie_to_other * 100)}%
                            </span>
                          )}
                          <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                            প্রভাব: {Math.round(cand.influence_score * 100)}%
                          </span>
                          <span className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                            নির্ভরযোগ্যতা: {Math.round(cand.reliability_score * 100)}%
                          </span>
                        </div>

                        {/* Path description */}
                        <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5 pt-0.5">
                          <span className="font-semibold text-slate-600 dark:text-slate-300">পথ:</span>
                          <span>{cand.path_description}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
