import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import {
  Building2,
  Plus,
  Search,
  Loader2,
  ExternalLink,
  Phone,
  MapPin,
} from 'lucide-react';
import { apiFetch, type InstitutionResponse } from '../api/client';
import { InstitutionFormModal } from '../components/institutions/InstitutionFormModal';

export function InstitutionsPage(): React.ReactElement {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const [searchQuery, setSearchQuery] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery<{ items: InstitutionResponse[] }>({
    queryKey: ['institutions', { searchQuery, typeFilter }],
    queryFn: async () => {
      const params = new URLSearchParams();
      if (searchQuery.trim()) params.set('q', searchQuery.trim());
      if (typeFilter) params.set('category', typeFilter);
      return apiFetch<{ items: InstitutionResponse[] }>(`/api/v1/institutions?${params.toString()}`);
    },
  });

  const institutions = data?.items || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {t('institutions.title')}
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            কোম্পানি, বিশ্ববিদ্যালয়, ব্যাংক ও অন্যান্য সংস্থা
          </p>
        </div>

        <button
          type="button"
          onClick={() => setIsCreateModalOpen(true)}
          className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-md shadow-blue-500/20 hover:bg-blue-700 transition"
        >
          <Plus className="h-4 w-4" />
          <span>{t('institutions.add')}</span>
        </button>
      </div>

      {/* Search & Filter Bar */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center rounded-2xl border border-slate-200 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-slate-950">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="প্রতিষ্ঠানের নাম দিয়ে খুঁজুন..."
            className="block w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-10 pr-4 text-xs focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-800 dark:bg-slate-900 dark:text-white"
          />
        </div>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
        >
          <option value="">সকল ধরন (All Types)</option>
          <option value="business">ব্যবসা / কোম্পানি</option>
          <option value="govt_office">সরকারি দপ্তর</option>
          <option value="school">শিক্ষা প্রতিষ্ঠান</option>
          <option value="bank">ব্যাংক</option>
          <option value="hospital">হাসপাতাল</option>
          <option value="ngo">এনজিও</option>
          <option value="other">অন্যান্য</option>
        </select>
      </div>

      {/* Grid */}
      {isLoading ? (
        <div className="flex h-64 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-8 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          প্রতিষ্ঠান লোড করতে ব্যর্থ হয়েছে
        </div>
      ) : institutions.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-slate-200 bg-white p-12 text-center dark:border-slate-800 dark:bg-slate-950">
          <Building2 className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-700" />
          <h3 className="mt-4 text-sm font-bold text-slate-900 dark:text-white">
            কোনো প্রতিষ্ঠান পাওয়া যায়নি
          </h3>
          <button
            type="button"
            onClick={() => setIsCreateModalOpen(true)}
            className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>নতুন প্রতিষ্ঠান তৈরি করুন</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {institutions.map((inst) => (
            <div
              key={inst.id}
              onClick={() => navigate(`/institutions/${inst.id}`)}
              className="group flex cursor-pointer flex-col justify-between rounded-3xl border border-slate-200 bg-white p-5 shadow-sm hover:border-blue-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-950 dark:hover:border-blue-700/60 transition"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
                      <Building2 className="h-6 w-6" />
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-slate-900 group-hover:text-blue-600 dark:text-white dark:group-hover:text-blue-400 transition">
                        {inst.name}
                      </h4>
                      <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                        {inst.type}
                      </span>
                    </div>
                  </div>
                  <ExternalLink className="h-4 w-4 text-slate-400 opacity-0 group-hover:opacity-100 transition" />
                </div>

                <div className="mt-3.5 space-y-1 text-[11px] text-slate-500 dark:text-slate-400">
                  {inst.phone && (
                    <div className="flex items-center gap-1.5">
                      <Phone className="h-3 w-3 text-slate-400" />
                      <span className="font-mono">{inst.phone}</span>
                    </div>
                  )}
                  {(inst.address_detail || inst.upazila_id) && (
                    <div className="flex items-center gap-1.5">
                      <MapPin className="h-3 w-3 text-slate-400" />
                      <span>{inst.address_detail || 'বাংলাদেশ'}</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-4 border-t border-slate-100 dark:border-slate-800/80 pt-2.5 text-[10px] text-blue-600 dark:text-blue-400 font-semibold flex justify-end">
                <span>বিস্তারিত দেখুন →</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Modal */}
      <InstitutionFormModal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        onSuccess={() => refetch()}
      />
    </div>
  );
}
