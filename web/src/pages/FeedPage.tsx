import React, { useState } from 'react';
import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Sparkles,
  AlertCircle,
  Clock,
  Filter,
  ChevronDown,
  Loader2,
  Rss,
} from 'lucide-react';
import { apiFetch, type FeedItemResponse, type Schemas } from '../api/client';
import { FeedComposer } from '../components/feed/FeedComposer';
import { FeedCard } from '../components/feed/FeedCard';
import { LocationPicker } from '../components/common/LocationPicker';

type FeedResponse = Schemas['FeedResponse'];

export function FeedPage(): React.ReactElement {
  const { t } = useTranslation();
  const queryClient = useQueryClient();

  const [tab, setTab] = useState<'smart' | 'important' | 'latest'>('smart');
  const [category, setCategory] = useState<string>('');
  const [isFilterOpen, setIsFilterOpen] = useState(false);
  const [divisionId, setDivisionId] = useState<number | null>(null);
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [upazilaId, setUpazilaId] = useState<number | null>(null);

  const {
    data,
    isLoading,
    isError,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    refetch,
  } = useInfiniteQuery<FeedResponse>({
    queryKey: ['feed', { tab, category, divisionId, districtId, upazilaId }],
    queryFn: async ({ pageParam }) => {
      const params = new URLSearchParams();
      params.set('tab', tab);
      if (category) params.set('category', category);
      if (divisionId) params.set('division_id', String(divisionId));
      if (districtId) params.set('district_id', String(districtId));
      if (upazilaId) params.set('upazila_id', String(upazilaId));
      if (pageParam) params.set('cursor', String(pageParam));
      params.set('limit', '25');

      return apiFetch<FeedResponse>(`/api/v1/feed?${params.toString()}`);
    },
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor || undefined,
  });

  const pinMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/api/v1/notes/${id}/pin`, { method: 'POST' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['feed'] });
    },
  });

  const resolveMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/api/v1/notes/${id}/resolve`, { method: 'POST' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['feed'] });
    },
  });

  const allItems: FeedItemResponse[] =
    data?.pages.flatMap((page) => page.items) || [];

  const tabs = [
    { key: 'smart' as const, label: t('feed.tab_smart'), icon: Sparkles },
    { key: 'important' as const, label: t('feed.tab_important'), icon: AlertCircle },
    { key: 'latest' as const, label: t('feed.tab_latest'), icon: Clock },
  ];

  const hasLocationFilter = Boolean(divisionId || districtId || upazilaId);

  return (
    <div className="space-y-6">
      {/* Title */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          {t('feed.title')}
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          {t('feed.subtitle')}
        </p>
      </div>

      {/* Top Quick-post Composer */}
      <FeedComposer onSuccess={() => refetch()} />

      {/* Filter & Tabs Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-slate-950">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          {/* Feed Tabs */}
          <div className="flex items-center gap-1">
            {tabs.map((tb) => {
              const Icon = tb.icon;
              const isActive = tab === tb.key;
              return (
                <button
                  key={tb.key}
                  type="button"
                  onClick={() => setTab(tb.key)}
                  className={`flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                    isActive
                      ? 'bg-blue-600 text-white shadow-sm'
                      : 'text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-900'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{tb.label}</span>
                </button>
              );
            })}
          </div>

          {/* Right filters */}
          <div className="flex items-center gap-2">
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
            >
              <option value="">সকল ক্যাটাগরি</option>
              <option value="general">সাধারণ</option>
              <option value="meeting">মিটিং</option>
              <option value="money">অর্থ লেনদেন</option>
              <option value="intel">ইন্টেলিজেন্স</option>
              <option value="conflict">দ্বন্দ্ব / বিরোধ</option>
            </select>

            <button
              type="button"
              onClick={() => setIsFilterOpen((prev) => !prev)}
              className={`flex items-center gap-1 rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                hasLocationFilter || isFilterOpen
                  ? 'border-blue-300 bg-blue-50 text-blue-700 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-300'
                  : 'border-slate-200 bg-slate-50 text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400'
              }`}
            >
              <Filter className="h-3.5 w-3.5" />
              <span>এলাকা</span>
              <ChevronDown
                className={`h-3 w-3 transition-transform ${
                  isFilterOpen ? 'rotate-180' : ''
                }`}
              />
            </button>
          </div>
        </div>

        {/* Expandable Location Filter */}
        {isFilterOpen && (
          <div className="mt-3 pt-3 border-t border-slate-100 dark:border-slate-800">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                এলাকা অনুসারে ফিড ফিল্টার
              </span>
              {hasLocationFilter && (
                <button
                  type="button"
                  onClick={() => {
                    setDivisionId(null);
                    setDistrictId(null);
                    setUpazilaId(null);
                  }}
                  className="text-[11px] font-medium text-blue-600 hover:underline dark:text-blue-400"
                >
                  ফিল্টার মুছুন
                </button>
              )}
            </div>
            <LocationPicker
              divisionId={divisionId}
              districtId={districtId}
              upazilaId={upazilaId}
              showParaVillage={false}
              onChange={(loc) => {
                setDivisionId(loc.divisionId);
                setDistrictId(loc.districtId);
                setUpazilaId(loc.upazilaId);
              }}
            />
          </div>
        )}
      </div>

      {/* Feed Stream */}
      {isLoading ? (
        <div className="flex h-64 items-center justify-center">
          <div className="flex flex-col items-center gap-2 text-slate-400">
            <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
            <span className="text-xs">{t('common.loading')}</span>
          </div>
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          ফিড লোড করতে ব্যর্থ হয়েছে
        </div>
      ) : allItems.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-slate-200 bg-white p-12 text-center dark:border-slate-800 dark:bg-slate-950">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
            <Rss className="h-7 w-7" />
          </div>
          <h3 className="mt-4 text-sm font-bold text-slate-900 dark:text-white">
            কোনো ফিড আইটেম পাওয়া যায়নি
          </h3>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            উপরের কম্পোজার ব্যবহার করে প্রথম নোট পোস্ট করুন।
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {allItems.map((item) => (
            <FeedCard
              key={item.id}
              item={item}
              onPin={(id) => pinMutation.mutate(id)}
              onResolve={(id) => resolveMutation.mutate(id)}
            />
          ))}

          {hasNextPage && (
            <div className="flex justify-center pt-4">
              <button
                type="button"
                onClick={() => fetchNextPage()}
                disabled={isFetchingNextPage}
                className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 disabled:opacity-50 transition"
              >
                {isFetchingNextPage ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span>লোড হচ্ছে...</span>
                  </>
                ) : (
                  <span>আরও দেখুন</span>
                )}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
