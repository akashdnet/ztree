import React, { useState, useEffect } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  Search,
  MapPin,
  Users,
  Building2,
  FolderTree,
  Loader2,
  Sparkles,
  ExternalLink,
  Tag,
} from 'lucide-react';
import {
  apiFetch,
  type Schemas,
  type PersonResponse,
  type InstitutionResponse,
  type GroupResponse,
} from '../api/client';

type OmniSearchResponse = Schemas['OmniSearchResponse'];
type OmniSearchResultItem = Schemas['OmniSearchResultItem'];

interface LocationSearchCounts {
  persons: number;
  institutions: number;
  groups: number;
}

interface LocationSearchResult {
  resolved_locations?: Array<{
    id: number;
    name_bn: string;
    name_en: string;
    level: string;
  }>;
  persons?: PersonResponse[];
  institutions?: InstitutionResponse[];
  groups?: GroupResponse[];
  counts?: LocationSearchCounts;
}

export function SearchPage(): React.ReactElement {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialTab = searchParams.get('tab') === 'location' ? 'location' : 'omni';
  const initialQuery = searchParams.get('q') || '';

  const [activeTab, setActiveTab] = useState<'omni' | 'location'>(initialTab);
  const [query, setQuery] = useState(initialQuery);
  const [debouncedQuery, setDebouncedQuery] = useState(initialQuery);
  const [locationEntityTab, setLocationEntityTab] = useState<'persons' | 'institutions' | 'groups'>('persons');

  // Debounce search query
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(query);
      if (query.trim()) {
        setSearchParams({ tab: activeTab, q: query.trim() });
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [query, activeTab, setSearchParams]);

  // Omni Search Query
  const {
    data: omniData,
    isLoading: isOmniLoading,
    isError: isOmniError,
  } = useQuery<OmniSearchResponse>({
    queryKey: ['omni-search', debouncedQuery],
    queryFn: () =>
      apiFetch<OmniSearchResponse>(
        `/api/v1/search/omni?q=${encodeURIComponent(debouncedQuery.trim())}&limit=20`
      ),
    enabled: activeTab === 'omni' && debouncedQuery.trim().length >= 1,
  });

  // Location Search Query
  const {
    data: locationData,
    isLoading: isLocLoading,
    isError: isLocError,
  } = useQuery<LocationSearchResult>({
    queryKey: ['location-search', debouncedQuery],
    queryFn: () =>
      apiFetch<LocationSearchResult>(
        `/api/v1/search/location?q=${encodeURIComponent(debouncedQuery.trim())}&limit=20`
      ),
    enabled: activeTab === 'location' && debouncedQuery.trim().length >= 1,
  });

  const omniResults: OmniSearchResultItem[] = omniData?.results || [];

  return (
    <div className="space-y-6">
      {/* Page Title */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          {t('search.title')}
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          নাম, ফোন নম্বর, নোট, সম্পর্কের বিবরণ ও ভৌগোলিক অনুসন্ধান
        </p>
      </div>

      {/* Tabs: Omni vs Location */}
      <div className="flex border-b border-slate-200 dark:border-slate-800 gap-2">
        <button
          type="button"
          onClick={() => {
            setActiveTab('omni');
            setSearchParams({ tab: 'omni', q: query });
          }}
          className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition ${
            activeTab === 'omni'
              ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400'
          }`}
        >
          <Sparkles className="h-4 w-4" />
          <span>Omni Search (গ্লোবাল সার্চ)</span>
        </button>

        <button
          type="button"
          onClick={() => {
            setActiveTab('location');
            setSearchParams({ tab: 'location', q: query });
          }}
          className={`flex items-center gap-2 border-b-2 px-4 py-3 text-xs font-bold transition ${
            activeTab === 'location'
              ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400'
          }`}
        >
          <MapPin className="h-4 w-4" />
          <span>Location Search (এলাকা ভিত্তিক)</span>
        </button>
      </div>

      {/* Search Input Box */}
      <div className="relative">
        <Search className="pointer-events-none absolute left-4 top-3.5 h-5 w-5 text-slate-400" />
        <input
          type="text"
          autoFocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            activeTab === 'omni'
              ? 'যেকোনো নাম, ফোন, সম্পর্কের তথ্য বা নোটের কথা লিখুন...'
              : 'বিভাগ, জেলা, উপজেলা বা গ্রামের নাম লিখুন (যেমন: ঢাকা, মিরপুর, Savar)...'
          }
          className="block w-full rounded-2xl border border-slate-300 bg-white py-3.5 pl-12 pr-4 text-sm font-medium placeholder-slate-400 shadow-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-800 dark:bg-slate-950 dark:text-white"
        />
      </div>

      {/* Omni Search Tab Results */}
      {activeTab === 'omni' && (
        <div>
          {isOmniLoading ? (
            <div className="flex h-48 items-center justify-center">
              <div className="flex flex-col items-center gap-2 text-slate-400">
                <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
                <span className="text-xs">{t('common.loading')}</span>
              </div>
            </div>
          ) : isOmniError ? (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
              অনুসন্ধান সম্পন্ন করতে সমস্যা হয়েছে
            </div>
          ) : !debouncedQuery.trim() ? (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-12 text-center text-xs text-slate-400 dark:border-slate-800 dark:bg-slate-950">
              খুঁজতে সার্চ বক্সে কিছু লিখুন (নাম, ফোন, সম্পর্কের তথ্য বা নোট)
            </div>
          ) : omniResults.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-12 text-center text-xs text-slate-400 dark:border-slate-800 dark:bg-slate-950">
              "{debouncedQuery}" এর সাথে কোনো মিল পাওয়া যায়নি
            </div>
          ) : (
            <div className="space-y-4">
              <div className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                {omniResults.length} {t('search.matches')}
              </div>

              <div className="space-y-3">
                {omniResults.map((item, idx) => (
                  <div
                    key={item.person?.id || idx}
                    className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm hover:border-blue-300 dark:border-slate-800 dark:bg-slate-950 dark:hover:border-blue-700/60 transition"
                  >
                    {/* Header */}
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-start gap-3">
                        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-blue-100 font-bold text-sm text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                          {item.person?.full_name.slice(0, 2).toUpperCase() || 'P'}
                        </div>

                        <div>
                          <div className="flex items-center gap-2">
                            <a
                              href={`/persons/${item.person?.id}`}
                              className="text-sm font-bold text-slate-900 hover:text-blue-600 dark:text-white dark:hover:text-blue-400 transition"
                            >
                              {item.person?.full_name}
                            </a>
                            <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                              {item.total_matches} মিল
                            </span>
                          </div>

                          <div className="mt-1 flex flex-wrap gap-1">
                            {item.matched_fields?.map((mf, mIdx) => (
                              <span
                                key={mIdx}
                                className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-1.5 py-0.5 text-[10px] font-medium text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                              >
                                <Tag className="h-2.5 w-2.5" />
                                <span>{mf}</span>
                              </span>
                            ))}
                          </div>
                        </div>
                      </div>

                      <a
                        href={`/persons/${item.person?.id}`}
                        className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-blue-600 hover:bg-slate-50 dark:border-slate-800 dark:text-blue-400 dark:hover:bg-slate-900 transition"
                      >
                        <span>প্রোফাইল</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    </div>

                    {/* Snippets with <mark> highlighting */}
                    {item.snippets && item.snippets.length > 0 && (
                      <div className="mt-3.5 space-y-2 border-t border-slate-100 dark:border-slate-800/80 pt-3">
                        {item.snippets.map((snip, sIdx) => (
                          <div
                            key={sIdx}
                            className="rounded-xl bg-slate-50 p-2.5 text-xs text-slate-700 dark:bg-slate-900 dark:text-slate-300 leading-relaxed font-sans"
                          >
                            <span className="mr-2 inline-block rounded bg-slate-200/80 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                              {snip.source}
                            </span>
                            <span
                              dangerouslySetInnerHTML={{
                                __html: snip.text,
                              }}
                            />
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Location Search Tab Results */}
      {activeTab === 'location' && (
        <div className="space-y-4">
          {isLocLoading ? (
            <div className="flex h-48 items-center justify-center">
              <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
            </div>
          ) : isLocError ? (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
              এলাকা অনুসন্ধান ব্যর্থ হয়েছে
            </div>
          ) : !debouncedQuery.trim() ? (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-12 text-center text-xs text-slate-400 dark:border-slate-800 dark:bg-slate-950">
              এলাকার নাম লিখে খুঁজুন (যেমন: ঢাকা, Savar, মিরপুর, খুলনা)
            </div>
          ) : (
            <div className="space-y-4">
              {/* Resolved Locations Pills */}
              {locationData?.resolved_locations &&
                locationData.resolved_locations.length > 0 && (
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="text-xs font-semibold text-slate-500">
                      শনাক্তকৃত এলাকা:
                    </span>
                    {locationData.resolved_locations.map((loc) => (
                      <span
                        key={loc.id}
                        className="rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/60"
                      >
                        {loc.name_bn} ({loc.name_en}) • {loc.level}
                      </span>
                    ))}
                  </div>
                )}

              {/* Sub-tabs: Persons, Institutions, Groups */}
              <div className="flex gap-2 border-b border-slate-200 dark:border-slate-800">
                <button
                  type="button"
                  onClick={() => setLocationEntityTab('persons')}
                  className={`flex items-center gap-1.5 border-b-2 px-3.5 py-2 text-xs font-bold transition ${
                    locationEntityTab === 'persons'
                      ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Users className="h-3.5 w-3.5" />
                  <span>
                    ব্যক্তিবর্গ ({locationData?.counts?.persons || 0})
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => setLocationEntityTab('institutions')}
                  className={`flex items-center gap-1.5 border-b-2 px-3.5 py-2 text-xs font-bold transition ${
                    locationEntityTab === 'institutions'
                      ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Building2 className="h-3.5 w-3.5" />
                  <span>
                    প্রতিষ্ঠান ({locationData?.counts?.institutions || 0})
                  </span>
                </button>

                <button
                  type="button"
                  onClick={() => setLocationEntityTab('groups')}
                  className={`flex items-center gap-1.5 border-b-2 px-3.5 py-2 text-xs font-bold transition ${
                    locationEntityTab === 'groups'
                      ? 'border-blue-600 text-blue-600 dark:border-blue-400 dark:text-blue-400'
                      : 'border-transparent text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <FolderTree className="h-3.5 w-3.5" />
                  <span>
                    গ্রুপ ({locationData?.counts?.groups || 0})
                  </span>
                </button>
              </div>

              {/* List */}
              {locationEntityTab === 'persons' && (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {(locationData?.persons || []).map((p) => (
                    <div
                      key={p.id}
                      onClick={() => navigate(`/persons/${p.id}`)}
                      className="flex cursor-pointer items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 hover:border-blue-300 dark:border-slate-800 dark:bg-slate-950 transition"
                    >
                      <div>
                        <h4 className="text-xs font-bold text-slate-900 dark:text-white">
                          {p.full_name}
                        </h4>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          {p.occupation || 'পেশা নেই'} • {p.upazila_name || ''}
                        </p>
                      </div>
                      <ExternalLink className="h-4 w-4 text-slate-400" />
                    </div>
                  ))}
                </div>
              )}

              {locationEntityTab === 'institutions' && (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {(locationData?.institutions || []).map((inst) => (
                    <div
                      key={inst.id}
                      onClick={() => navigate(`/institutions/${inst.id}`)}
                      className="flex cursor-pointer items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 hover:border-blue-300 dark:border-slate-800 dark:bg-slate-950 transition"
                    >
                      <div>
                        <h4 className="text-xs font-bold text-slate-900 dark:text-white">
                          {inst.name}
                        </h4>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          {inst.type}
                        </p>
                      </div>
                      <ExternalLink className="h-4 w-4 text-slate-400" />
                    </div>
                  ))}
                </div>
              )}

              {locationEntityTab === 'groups' && (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {(locationData?.groups || []).map((grp) => (
                    <div
                      key={grp.id}
                      onClick={() => navigate(`/groups/${grp.id}`)}
                      className="flex cursor-pointer items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 hover:border-blue-300 dark:border-slate-800 dark:bg-slate-950 transition"
                    >
                      <div>
                        <h4 className="text-xs font-bold text-slate-900 dark:text-white">
                          {grp.name}
                        </h4>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          {grp.kind}
                        </p>
                      </div>
                      <ExternalLink className="h-4 w-4 text-slate-400" />
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
