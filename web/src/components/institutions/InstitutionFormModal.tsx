import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { X, Building2, Loader2, Save } from 'lucide-react';
import { apiFetch, type InstitutionResponse } from '../../api/client';
import { LocationPicker } from '../common/LocationPicker';

interface InstitutionFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (inst: InstitutionResponse) => void;
  initialData?: InstitutionResponse | null;
}

export function InstitutionFormModal({
  isOpen,
  onClose,
  onSuccess,
  initialData,
}: InstitutionFormModalProps): React.ReactElement | null {
  const { t } = useTranslation();

  const [name, setName] = useState(initialData?.name || '');
  const [nameEn, setNameEn] = useState(initialData?.name_en || '');
  const [type, setType] = useState<
    'business' | 'other' | 'bank' | 'govt_office' | 'school' | 'hospital' | 'ngo'
  >(initialData?.type || 'business');
  const [phone, setPhone] = useState(initialData?.phone || '');
  const [addressDetail, setAddressDetail] = useState(initialData?.address_detail || '');
  const [divisionId, setDivisionId] = useState<number | null>(initialData?.division_id || null);
  const [districtId, setDistrictId] = useState<number | null>(initialData?.district_id || null);
  const [upazilaId, setUpazilaId] = useState<number | null>(initialData?.upazila_id || null);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;

    setError(null);
    setIsSubmitting(true);

    const payload = {
      name: name.trim(),
      name_en: nameEn.trim() || null,
      type,
      phone: phone.trim() || null,
      address_detail: addressDetail.trim() || null,
      division_id: divisionId,
      district_id: districtId,
      upazila_id: upazilaId,
    };

    try {
      let res: InstitutionResponse;
      if (initialData?.id) {
        res = await apiFetch<InstitutionResponse>(`/api/v1/institutions/${initialData.id}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
      } else {
        res = await apiFetch<InstitutionResponse>('/api/v1/institutions', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      }
      onSuccess(res);
      onClose();
    } catch (err: any) {
      setError(err.message || 'প্রতিষ্ঠান সংরক্ষণ করতে ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-xl max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-blue-100 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {initialData ? t('common.edit') : t('institutions.add')}
              </h3>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                প্রতিষ্ঠানের নাম *
              </label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="যেমন: ঢাকা বিশ্ববিদ্যালয়, গ্রামীণফোন"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                ইংরেজি নাম (ঐচ্ছিক)
              </label>
              <input
                type="text"
                value={nameEn}
                onChange={(e) => setNameEn(e.target.value)}
                placeholder="e.g. Dhaka University"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                প্রতিষ্ঠানের ধরন (Type)
              </label>
              <select
                value={type}
                onChange={(e) => setType(e.target.value as any)}
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                <option value="business">ব্যবসা / কোম্পানি (Business)</option>
                <option value="govt_office">সরকারি দপ্তর (Govt Office)</option>
                <option value="school">শিক্ষা প্রতিষ্ঠান (School / Univ)</option>
                <option value="bank">ব্যাংক / আর্থিক সংস্থা (Bank)</option>
                <option value="hospital">হাসপাতাল (Hospital)</option>
                <option value="ngo">এনজিও / সংস্থা (NGO)</option>
                <option value="other">অন্যান্য (Other)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                যোগাযোগের ফোন নম্বর
              </label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="02-..., 017..."
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>
          </div>

          {/* Location picker */}
          <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-900/40">
            <div className="text-xs font-semibold text-slate-900 dark:text-white mb-2">
              অবস্থান (Location)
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

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              বিস্তারিত ঠিকানা / রোড
            </label>
            <input
              type="text"
              value={addressDetail}
              onChange={(e) => setAddressDetail(e.target.value)}
              placeholder="রোড নং, বাড়ি নং, এলাকা..."
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100 dark:border-slate-800">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 transition"
            >
              {t('common.cancel')}
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-blue-500/20 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500/30 disabled:opacity-50 transition"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>সংরক্ষণ হচ্ছে...</span>
                </>
              ) : (
                <>
                  <Save className="h-3.5 w-3.5" />
                  <span>{t('common.save')}</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
