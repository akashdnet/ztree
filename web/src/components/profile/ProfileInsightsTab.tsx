import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Activity,
  AlertOctagon,
  Calendar,
  CheckCircle2,
  Clock,
  HelpCircle,
  Loader2,
  ShieldAlert,
  TrendingUp,
  Zap,
} from 'lucide-react';
import {
  apiFetch,
  type PersonBehavioralMetricsResponse,
  type TimePatternsResponse,
} from '../../api/client';

interface ProfileInsightsTabProps {
  personId: string;
}

export function ProfileInsightsTab({
  personId,
}: ProfileInsightsTabProps): React.ReactElement {
  const { t } = useTranslation();

  const {
    data: metrics,
    isLoading: isMetricsLoading,
    isError: isMetricsError,
  } = useQuery<PersonBehavioralMetricsResponse>({
    queryKey: ['person-metrics', personId],
    queryFn: () => apiFetch<PersonBehavioralMetricsResponse>(`/api/v1/intel/person/${personId}/metrics`),
    enabled: !!personId,
  });

  const {
    data: timeData,
    isLoading: isTimeLoading,
  } = useQuery<TimePatternsResponse>({
    queryKey: ['person-time-patterns', personId],
    queryFn: () => apiFetch<TimePatternsResponse>(`/api/v1/intel/time-patterns?person_id=${personId}`),
    enabled: !!personId,
  });

  if (isMetricsLoading || isTimeLoading) {
    return (
      <div className="flex h-48 items-center justify-center">
        <div className="flex flex-col items-center gap-2 text-slate-400">
          <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
          <span className="text-xs">{t('common.loading')}</span>
        </div>
      </div>
    );
  }

  if (isMetricsError || !metrics) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
        আচরণগত তথ্য লোড করা যায়নি।
      </div>
    );
  }

  const confidenceBadge = (conf: 'low' | 'medium' | 'high', n: number) => {
    if (n < 3) {
      return (
        <span className="inline-flex items-center gap-1 rounded-md bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
          <HelpCircle className="h-3 w-3" />
          {t('intel.metrics.insufficient_data')}
        </span>
      );
    }
    const colors = {
      high: 'bg-green-100 text-green-800 dark:bg-green-950 dark:text-green-300',
      medium: 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300',
      low: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300',
    };
    return (
      <span className={`rounded-md px-2 py-0.5 text-[10px] font-bold uppercase ${colors[conf]}`}>
        {conf} আস্থা (n={n})
      </span>
    );
  };

  const personPattern = timeData?.person_patterns?.[0];
  const syncPairs = timeData?.sync_activity_pairs || [];

  return (
    <div className="space-y-6">
      {/* 6 Behavioral Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {/* 1. Reliability */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                {t('intel.metrics.reliability')}
              </span>
              {confidenceBadge(metrics.reliability.confidence, metrics.reliability.n)}
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-slate-900 dark:text-white">
                {metrics.reliability.value !== null ? `${metrics.reliability.value}%` : 'N/A'}
              </span>
              <span className="text-xs text-slate-400">ল্যাপ্লাস স্মুথিং</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {metrics.reliability.explanation}
            </p>
          </div>
          {metrics.reliability.evidence.length > 0 && (
            <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950/60 space-y-1 text-[11px] text-slate-600 dark:text-slate-400 border border-slate-100 dark:border-slate-800/80">
              <div className="font-semibold text-slate-700 dark:text-slate-300">সাম্প্রতিক প্রতিশ্রুতি:</div>
              {metrics.reliability.evidence.slice(0, 3).map((ev: any, idx: number) => (
                <div key={idx} className="flex justify-between items-center">
                  <span>মেয়াদ: {ev.due_date || 'N/A'}</span>
                  <span className={ev.status === 'kept' ? 'text-green-600 font-bold' : 'text-red-500 font-bold'}>
                    {ev.status === 'kept' ? 'রক্ষিত' : 'ভঙ্গ'}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 2. Loyalty Volatility */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <Activity className="h-4 w-4 text-indigo-600" />
                {t('intel.metrics.loyalty_volatility')}
              </span>
              {confidenceBadge(metrics.loyalty_volatility.confidence, metrics.loyalty_volatility.n)}
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-slate-900 dark:text-white">
                {metrics.loyalty_volatility.value !== null ? `${metrics.loyalty_volatility.value}%` : '0%'}
              </span>
              <span className="text-xs text-slate-400">৩৬৫ দিন</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {metrics.loyalty_volatility.explanation}
            </p>
          </div>
          {metrics.loyalty_volatility.evidence.length > 0 && (
            <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950/60 space-y-1 text-[11px] text-slate-600 dark:text-slate-400 border border-slate-100 dark:border-slate-800/80">
              <div className="font-semibold text-slate-700 dark:text-slate-300">অস্থিরতার ইভেন্ট:</div>
              {metrics.loyalty_volatility.evidence.slice(0, 2).map((ev: any, idx: number) => (
                <div key={idx} className="truncate">
                  • {ev.event}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 3. Conflict Proneness */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <AlertOctagon className="h-4 w-4 text-rose-600" />
                {t('intel.metrics.conflict_proneness')}
              </span>
              {confidenceBadge(metrics.conflict_proneness.confidence, metrics.conflict_proneness.n)}
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-slate-900 dark:text-white">
                {metrics.conflict_proneness.value !== null ? `${metrics.conflict_proneness.value}%` : '0%'}
              </span>
              <span className="text-xs text-slate-400">বিরোধ + নেতিবাচক নোট</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {metrics.conflict_proneness.explanation}
            </p>
          </div>
          {metrics.conflict_proneness.evidence.length > 0 && (
            <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950/60 space-y-1 text-[11px] text-slate-600 dark:text-slate-400 border border-slate-100 dark:border-slate-800/80">
              {metrics.conflict_proneness.evidence.map((ev: any, idx: number) => (
                <div key={idx}>
                  {ev.conflict_edges !== undefined && (
                    <div>সক্রিয় বিরোধ: {ev.conflict_edges}/{ev.total_edges}</div>
                  )}
                  {ev.neg_notes_180d !== undefined && (
                    <div>১৮০ দিনে নেতিবাচক নোট: {ev.neg_notes_180d}/{ev.notes_180d}</div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 4. Unstable Triangles */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <ShieldAlert className="h-4 w-4 text-amber-500" />
                {t('intel.metrics.unstable_triangles')}
              </span>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                গঠনগত ভারসাম্য
              </span>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-slate-900 dark:text-white">
                {metrics.unstable_triangles.value || 0}টি
              </span>
              <span className="text-xs text-slate-400">দ্বৈত টানাপোড়েন</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {metrics.unstable_triangles.explanation}
            </p>
          </div>
          {metrics.unstable_triangles.evidence.length > 0 && (
            <div className="rounded-xl bg-amber-50/60 p-2.5 dark:bg-amber-950/30 text-[11px] text-amber-800 dark:text-amber-300 border border-amber-200/50 dark:border-amber-900/40">
              {metrics.unstable_triangles.evidence.length}টি ত্রিভুজে উভয়পক্ষের সাথে ইতিবাচক কিন্তু তাদের পারস্পরিক বিরোধ রয়েছে।
            </div>
          )}
        </div>

        {/* 5. Defection Signal */}
        <div
          className={`rounded-2xl border p-5 shadow-sm flex flex-col justify-between space-y-4 ${
            metrics.defection_signal.label === 'FLAGGED'
              ? 'border-red-300 bg-red-50/20 dark:border-red-900/50 dark:bg-red-950/20'
              : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
          }`}
        >
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <Zap className="h-4 w-4 text-amber-600" />
                {t('intel.metrics.defection_signal')}
              </span>
              <span
                className={`rounded-md px-2 py-0.5 text-[10px] font-bold ${
                  metrics.defection_signal.label === 'FLAGGED'
                    ? 'bg-red-600 text-white animate-pulse'
                    : 'bg-green-100 text-green-800 dark:bg-green-950 dark:text-green-300'
                }`}
              >
                {metrics.defection_signal.label}
              </span>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-slate-900 dark:text-white">
                {metrics.defection_signal.value || 0}
              </span>
              <span className="text-xs text-slate-400">ঝুঁকি সূচক (থ্রেশহোল্ড: ৫.০)</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {metrics.defection_signal.explanation}
            </p>
          </div>
          {metrics.defection_signal.evidence.length > 0 && (
            <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950/60 space-y-1 text-[11px] text-slate-600 dark:text-slate-400 border border-slate-100 dark:border-slate-800/80">
              {metrics.defection_signal.evidence.map((ev: any, idx: number) => (
                <div key={idx} className="flex justify-between">
                  <span>{ev.type}</span>
                  <span className="font-bold text-red-500">+{ev.points}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* 6. Influence Velocity */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <TrendingUp className="h-4 w-4 text-blue-600" />
                {t('intel.metrics.influence_velocity')}
              </span>
              <span className="rounded-md bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-800 dark:bg-blue-950 dark:text-blue-300 uppercase">
                {metrics.influence_velocity.label}
              </span>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-extrabold text-slate-900 dark:text-white">
                {metrics.influence_velocity.value !== null
                  ? `${metrics.influence_velocity.value > 0 ? '+' : ''}${Math.round((metrics.influence_velocity.value as number) * 100)}%`
                  : '০%'}
              </span>
              <span className="text-xs text-slate-400">৯০ দিনের প্রবণতা</span>
            </div>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {metrics.influence_velocity.explanation}
            </p>
          </div>
          {metrics.influence_velocity.evidence.length > 0 && (
            <div className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950/60 space-y-1 text-[11px] text-slate-600 dark:text-slate-400 border border-slate-100 dark:border-slate-800/80">
              {metrics.influence_velocity.evidence.map((ev: any, idx: number) => (
                <div key={idx} className="flex justify-between">
                  <span>বর্তমান প্রভাব স্কোর: {ev.current_influence}</span>
                  <span>মেনশন: {ev.mentions_90d}টি</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Time Patterns Section */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 space-y-4">
        <div className="flex items-center justify-between border-b border-slate-100 pb-3 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <Clock className="h-5 w-5 text-purple-600" />
            <h3 className="font-bold text-slate-900 dark:text-white text-sm">
              {t('intel.time_patterns_title')}
            </h3>
          </div>
          {personPattern && (
            <span className="text-xs text-slate-400">
              মোট নোট বিশ্লেষণ: {personPattern.total_notes}টি
            </span>
          )}
        </div>

        {personPattern && personPattern.has_sufficient_data ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="rounded-xl bg-purple-50/40 p-4 dark:bg-purple-950/20 border border-purple-100 dark:border-purple-900/30">
              <span className="text-xs font-semibold text-purple-700 dark:text-purple-300">
                {t('intel.peak_month')}
              </span>
              <div className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                {personPattern.peak_month_name_bn || personPattern.peak_month_name}
              </div>
            </div>
            <div className="rounded-xl bg-purple-50/40 p-4 dark:bg-purple-950/20 border border-purple-100 dark:border-purple-900/30">
              <span className="text-xs font-semibold text-purple-700 dark:text-purple-300">
                {t('intel.peak_weekday')}
              </span>
              <div className="mt-1 text-xl font-bold text-slate-900 dark:text-white">
                {personPattern.peak_weekday_name_bn || personPattern.peak_weekday_name}
              </div>
            </div>
          </div>
        ) : (
          <div className="rounded-xl bg-slate-50 p-4 text-xs text-slate-500 dark:bg-slate-950 dark:text-slate-400">
            সময়ভিত্তিক প্যাটার্ন বিশ্লেষণের জন্য ন্যূনতম ৮টি নোট থাকা আবশ্যক (বর্তমানে {personPattern?.total_notes || 0}টি নোট রয়েছে)।
          </div>
        )}

        {/* Synchronous activity pairs */}
        {syncPairs.length > 0 && (
          <div className="pt-2 space-y-2">
            <div className="text-xs font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
              <Calendar className="h-4 w-4 text-purple-600" />
              <span>অন্যান্য ব্যক্তিদের সাথে সমকালীন কার্যকলাপ ({syncPairs.length}টি জোড়া):</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {syncPairs.map((sp, idx) => {
                const other = sp.person_a.id === personId ? sp.person_b : sp.person_a;
                return (
                  <div
                    key={idx}
                    className="flex items-center justify-between rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900"
                  >
                    <div>
                      <div className="font-bold text-slate-900 dark:text-white">
                        {other.full_name}
                      </div>
                      <div className="text-[11px] text-slate-400">
                        সাদৃশ্য: {Math.round(sp.jaccard * 100)}% | যৌথ দিন: {sp.shared_days_count}
                      </div>
                    </div>
                    <span className="rounded-md bg-purple-100 px-2 py-0.5 text-[10px] font-bold text-purple-800 dark:bg-purple-950 dark:text-purple-300">
                      স্কোর: {sp.score}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
