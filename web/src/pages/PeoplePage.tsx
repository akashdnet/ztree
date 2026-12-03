import React, { useState } from 'react';
import { useInfiniteQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  UserPlus,
  Search,
  Filter,
  FileSpreadsheet,
  Loader2,
  Users,
  ChevronDown,
} from 'lucide-react';
import { apiFetch, type PersonResponse, type Schemas } from '../api/client';
import { PersonCard } from '../components/persons/PersonCard';
import { PersonFormModal } from '../components/persons/PersonFormModal';
import { BulkImportWizard } from '../components/persons/BulkImportWizard';
import { LocationPicker } from '../components/common/LocationPicker';

type PersonListResponse = Schemas['PaginatedResponse_PersonResponse_'];

export function PeoplePage(): React.ReactElement {
  const { t } = useTranslation();

  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [isFilterOpen, setIsFilterOpen] = useState(false);
  const [divisionId, setDivisionId] = useState<number | null>(null);
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [upazilaId, setUpazilaId] = useState<number | null>(null);

  const [isNewModalOpen, setIsNewModalOpen] = useState(false);
  const [isBulkImportOpen, setIsBulkImportOpen] = useState(false);

  // Debounce search query
  React.useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedQuery(searchQuery);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const {
    data,
    isLoading,
    isError,
    fetchNextPage,
    hasNextPage,
    isFetchingNextPage,
    refetch,
  } = useInfiniteQuery<PersonListResponse>({
    queryKey: [
      'persons',
      { debouncedQuery, divisionId, districtId, upazilaId },
    ],
    queryFn: async ({ pageParam }) => {
      const params = new URLSearchParams();
      if (debouncedQuery.trim()) params.set('q', debouncedQuery.trim());
      if (divisionId) params.set('division_id', String(divisionId));
      if (districtId) params.set('district_id', String(districtId));
      if (upazilaId) params.set('upazila_id', String(upazilaId));
      if (pageParam) params.set('cursor', String(pageParam));
      params.set('limit', '20');

      return apiFetch<PersonListResponse>(`/api/v1/persons?${params.toString()}`);
    },
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor || undefined,
  });

  const allPersons: PersonResponse[] =
    data?.pages.flatMap((page) => page.items) || [];

  const handlePersonCreated = () => {
    refetch();
  };

  const hasActiveFilters = Boolean(divisionId || districtId || upazilaId);

  const clearFilters = () => {
    setDivisionId(null);
    setDistrictId(null);
    setUpazilaId(null);
  };

  return (
    <div className="space-y-6">
      {/* Page Title & Actions */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {t('persons.title')}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            {t('persons.subtitle')}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setIsBulkImportOpen(true)}
            className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 transition"
          >
            <FileSpreadsheet className="h-4 w-4 text-emerald-500" />
            <span>{t('persons.bulk_import')}</span>
          </button>

          <button
            type="button"
            onClick={() => setIsNewModalOpen(true)}
            className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-blue-500/20 hover:bg-blue-700 transition"
          >
            <UserPlus className="h-4 w-4" />
            <span>{t('persons.add_person')}</span>
          </button>
        </div>
      </div>

      {/* Search & Filter Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-950">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder={t('persons.search_placeholder')}
              className="block w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-10 pr-4 text-xs placeholder-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-800 dark:bg-slate-900 dark:text-white dark:focus:bg-slate-950 transition"
            />
          </div>

          <button
            type="button"
            onClick={() => setIsFilterOpen((prev) => !prev)}
            className={`flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
              hasActiveFilters || isFilterOpen
                ? 'border-blue-300 bg-blue-50 text-blue-700 dark:border-blue-800 dark:bg-blue-950/50 dark:text-blue-300'
                : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800'
            }`}
          >
            <Filter className="h-3.5 w-3.5" />
            <span>{t('common.filter')}</span>
            <ChevronDown
              className={`h-3 w-3 transition-transform ${
                isFilterOpen ? 'rotate-180' : ''
              }`}
            />
          </button>
        </div>

        {/* Expandable Location Filter */}
        {isFilterOpen && (
          <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-800">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                {t('persons.location')}
              </span>
              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={clearFilters}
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

      {/* Persons List / Grid */}
      {isLoading ? (
        <div className="flex h-64 items-center justify-center">
          <div className="flex flex-col items-center gap-2 text-slate-400">
            <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
            <span className="text-xs">{t('common.loading')}</span>
          </div>
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          {t('common.error')}
        </div>
      ) : allPersons.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-slate-200 bg-white p-12 text-center dark:border-slate-800 dark:bg-slate-950">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
            <Users className="h-7 w-7" />
          </div>
          <h3 className="mt-4 text-sm font-bold text-slate-900 dark:text-white">
            {t('persons.no_persons')}
          </h3>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            নতুন ব্যক্তি যুক্ত করতে উপরের বাটনে ক্লিক করুন।
          </p>
          <button
            type="button"
            onClick={() => setIsNewModalOpen(true)}
            className="mt-5 inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
          >
            <UserPlus className="h-3.5 w-3.5" />
            <span>{t('persons.add_person')}</span>
          </button>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {allPersons.map((person) => (
              <PersonCard key={person.id} person={person} />
            ))}
          </div>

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

      {/* New Person Modal */}
      <PersonFormModal
        isOpen={isNewModalOpen}
        onClose={() => setIsNewModalOpen(false)}
        onSuccess={handlePersonCreated}
      />

      {/* Bulk Import Wizard */}
      <BulkImportWizard
        isOpen={isBulkImportOpen}
        onClose={() => setIsBulkImportOpen(false)}
        onSuccess={() => refetch()}
      />
    </div>
  );
}
