import React, { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { apiFetch } from '../../api/client';

export interface LocationDivision {
  id: number;
  name_en: string;
  name_bn: string;
  districts: LocationDistrict[];
}

export interface LocationDistrict {
  id: number;
  name_en: string;
  name_bn: string;
  upazilas: LocationUpazila[];
}

export interface LocationUpazila {
  id: number;
  name_en: string;
  name_bn: string;
}

export interface LocationData {
  divisions: LocationDivision[];
}

interface LocationPickerProps {
  divisionId?: number | null;
  districtId?: number | null;
  upazilaId?: number | null;
  paraVillage?: string | null;
  onChange: (loc: {
    divisionId: number | null;
    districtId: number | null;
    upazilaId: number | null;
    paraVillage: string | null;
  }) => void;
  showParaVillage?: boolean;
}

export function LocationPicker({
  divisionId,
  districtId,
  upazilaId,
  paraVillage,
  onChange,
  showParaVillage = true,
}: LocationPickerProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const isBn = !i18n.language.startsWith('en');

  const { data } = useQuery<LocationData>({
    queryKey: ['locations-tree'],
    queryFn: () => apiFetch<LocationData>('/api/v1/locations'),
    staleTime: 1000 * 60 * 60 * 24, // 24 hours
  });

  const divisions = data?.divisions || [];

  const selectedDivision = useMemo(() => {
    return divisions.find((d) => d.id === divisionId) || null;
  }, [divisions, divisionId]);

  const availableDistricts = useMemo(() => {
    return selectedDivision?.districts || [];
  }, [selectedDivision]);

  const selectedDistrict = useMemo(() => {
    return availableDistricts.find((d) => d.id === districtId) || null;
  }, [availableDistricts, districtId]);

  const availableUpazilas = useMemo(() => {
    return selectedDistrict?.upazilas || [];
  }, [selectedDistrict]);

  const handleDivisionChange = (newDivIdStr: string) => {
    const newDivId = newDivIdStr ? parseInt(newDivIdStr, 10) : null;
    onChange({
      divisionId: newDivId,
      districtId: null,
      upazilaId: null,
      paraVillage: paraVillage || null,
    });
  };

  const handleDistrictChange = (newDistIdStr: string) => {
    const newDistId = newDistIdStr ? parseInt(newDistIdStr, 10) : null;
    onChange({
      divisionId: divisionId ?? null,
      districtId: newDistId,
      upazilaId: null,
      paraVillage: paraVillage ?? null,
    });
  };

  const handleUpazilaChange = (newUpzIdStr: string) => {
    const newUpzId = newUpzIdStr ? parseInt(newUpzIdStr, 10) : null;
    onChange({
      divisionId: divisionId ?? null,
      districtId: districtId ?? null,
      upazilaId: newUpzId,
      paraVillage: paraVillage ?? null,
    });
  };

  const handleParaVillageChange = (val: string) => {
    onChange({
      divisionId: divisionId ?? null,
      districtId: districtId ?? null,
      upazilaId: upazilaId ?? null,
      paraVillage: val.trim() ? val : null,
    });
  };

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
        {/* Division */}
        <div>
          <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400 mb-1">
            {t('persons.division')}
          </label>
          <select
            value={divisionId ?? ''}
            onChange={(e) => handleDivisionChange(e.target.value)}
            className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
          >
            <option value="">{t('common.all')} / --</option>
            {divisions.map((d) => (
              <option key={d.id} value={d.id}>
                {isBn ? `${d.name_bn} (${d.name_en})` : `${d.name_en} (${d.name_bn})`}
              </option>
            ))}
          </select>
        </div>

        {/* District */}
        <div>
          <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400 mb-1">
            {t('persons.district')}
          </label>
          <select
            value={districtId ?? ''}
            disabled={!divisionId}
            onChange={(e) => handleDistrictChange(e.target.value)}
            className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
          >
            <option value="">{t('common.all')} / --</option>
            {availableDistricts.map((d) => (
              <option key={d.id} value={d.id}>
                {isBn ? `${d.name_bn} (${d.name_en})` : `${d.name_en} (${d.name_bn})`}
              </option>
            ))}
          </select>
        </div>

        {/* Upazila */}
        <div>
          <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400 mb-1">
            {t('persons.upazila')}
          </label>
          <select
            value={upazilaId ?? ''}
            disabled={!districtId}
            onChange={(e) => handleUpazilaChange(e.target.value)}
            className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
          >
            <option value="">{t('common.all')} / --</option>
            {availableUpazilas.map((u) => (
              <option key={u.id} value={u.id}>
                {isBn ? `${u.name_bn} (${u.name_en})` : `${u.name_en} (${u.name_bn})`}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Para / Village / Road */}
      {showParaVillage && (
        <div>
          <label className="block text-[11px] font-medium text-slate-500 dark:text-slate-400 mb-1">
            {t('persons.para_village')}
          </label>
          <input
            type="text"
            value={paraVillage ?? ''}
            onChange={(e) => handleParaVillageChange(e.target.value)}
            placeholder="পাড়া / গ্রাম / রোড / বাড়ি..."
            className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white dark:placeholder-slate-500"
          />
        </div>
      )}
    </div>
  );
}
