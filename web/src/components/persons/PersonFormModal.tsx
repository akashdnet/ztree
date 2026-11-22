import React, { useState, useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { X, UserPlus, Loader2, Save } from 'lucide-react';
import { apiFetch, type PersonResponse, type Schemas } from '../../api/client';
import { LocationPicker } from '../common/LocationPicker';
import { DuplicateWarningBanner, type DuplicateCandidate } from './DuplicateWarningBanner';

interface PersonFormModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (person: PersonResponse) => void;
  initialData?: PersonResponse | null;
}

export function PersonFormModal({
  isOpen,
  onClose,
  onSuccess,
  initialData,
}: PersonFormModalProps): React.ReactElement | null {
  const { t } = useTranslation();

  const [fullName, setFullName] = useState('');
  const [surname, setSurname] = useState('');
  const [nickname, setNickname] = useState('');
  const [gender, setGender] = useState('unknown');
  const [phonesStr, setPhonesStr] = useState('');
  const [occupation, setOccupation] = useState('');
  const [birthYear, setBirthYear] = useState<string>('');
  const [isSelf, setIsSelf] = useState(false);
  const [divisionId, setDivisionId] = useState<number | null>(null);
  const [districtId, setDistrictId] = useState<number | null>(null);
  const [upazilaId, setUpazilaId] = useState<number | null>(null);
  const [paraVillage, setParaVillage] = useState<string | null>(null);
  const [addressDetail, setAddressDetail] = useState('');

  const [duplicates, setDuplicates] = useState<DuplicateCandidate[]>([]);
  const [isCheckingDup, setIsCheckingDup] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const dupTimerRef = useRef<any>(null);

  useEffect(() => {
    if (initialData) {
      setFullName(initialData.full_name || '');
      setSurname(initialData.surname || '');
      setNickname(initialData.nickname || '');
      setGender(initialData.gender || 'unknown');
      setPhonesStr(initialData.phones ? initialData.phones.join(', ') : '');
      setOccupation(initialData.occupation || '');
      setBirthYear(initialData.birth_year ? String(initialData.birth_year) : '');
      setIsSelf(initialData.is_self || false);
      setDivisionId(initialData.division_id || null);
      setDistrictId(initialData.district_id || null);
      setUpazilaId(initialData.upazila_id || null);
      setParaVillage(initialData.para_village || null);
      setAddressDetail(initialData.address_detail || '');
    } else {
      setFullName('');
      setSurname('');
      setNickname('');
      setGender('unknown');
      setPhonesStr('');
      setOccupation('');
      setBirthYear('');
      setIsSelf(false);
      setDivisionId(null);
      setDistrictId(null);
      setUpazilaId(null);
      setParaVillage(null);
      setAddressDetail('');
    }
    setDuplicates([]);
    setError(null);
  }, [initialData, isOpen]);

  // Debounced live duplicate check (only for new person or when name changes)
  useEffect(() => {
    if (initialData || fullName.trim().length < 2) {
      setDuplicates([]);
      return;
    }

    if (dupTimerRef.current) {
      clearTimeout(dupTimerRef.current);
    }

    dupTimerRef.current = setTimeout(async () => {
      setIsCheckingDup(true);
      try {
        const parsedPhones = phonesStr
          .split(',')
          .map((p) => p.trim())
          .filter(Boolean);

        const res = await apiFetch<DuplicateCandidate[]>('/api/v1/persons/duplicate-check', {
          method: 'POST',
          body: JSON.stringify({
            full_name: fullName.trim(),
            phones: parsedPhones,
            upazila_id: upazilaId,
            para_village: paraVillage,
            birth_year: birthYear ? parseInt(birthYear, 10) : null,
          }),
        });

        setDuplicates(res || []);
      } catch {
        // duplicate check advisory failure should not block form
      } finally {
        setIsCheckingDup(false);
      }
    }, 400);

    return () => {
      if (dupTimerRef.current) {
        clearTimeout(dupTimerRef.current);
      }
    };
  }, [fullName, phonesStr, upazilaId, paraVillage, birthYear, initialData]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim()) return;

    setError(null);
    setIsSubmitting(true);

    const parsedPhones = phonesStr
      .split(',')
      .map((p) => p.trim())
      .filter(Boolean);

    const payload: Schemas['PersonCreate'] = {
      full_name: fullName.trim(),
      surname: surname.trim() || null,
      nickname: nickname.trim() || null,
      gender,
      phones: parsedPhones,
      occupation: occupation.trim() || null,
      birth_year: birthYear ? parseInt(birthYear, 10) : null,
      division_id: divisionId,
      district_id: districtId,
      upazila_id: upazilaId,
      para_village: paraVillage,
      address_detail: addressDetail.trim() || null,
      is_self: isSelf,
    };

    try {
      let result: PersonResponse;
      if (initialData?.id) {
        result = await apiFetch<PersonResponse>(`/api/v1/persons/${initialData.id}`, {
          method: 'PATCH',
          body: JSON.stringify(payload),
        });
      } else {
        result = await apiFetch<PersonResponse>('/api/v1/persons', {
          method: 'POST',
          body: JSON.stringify(payload),
        });
      }
      onSuccess(result);
      onClose();
    } catch (err: any) {
      setError(err.message || 'ব্যক্তি সংরক্ষণ করতে ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-8 w-full max-w-2xl rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl dark:border-slate-800 dark:bg-slate-950 sm:p-8">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-blue-100 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <UserPlus className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                {initialData ? t('common.edit') : t('persons.add_person')}
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t('persons.subtitle')}
              </p>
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

        {/* Live Duplicate Warning */}
        {duplicates.length > 0 && (
          <div className="mt-4">
            <DuplicateWarningBanner duplicates={duplicates} />
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('persons.name')} *
              </label>
              <div className="relative">
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="সম্পূর্ণ নাম লিখুন"
                  className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                />
                {isCheckingDup && (
                  <div className="absolute right-2.5 top-2.5">
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-slate-400" />
                  </div>
                )}
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                ডাকনাম (Nickname)
              </label>
              <input
                type="text"
                value={nickname}
                onChange={(e) => setNickname(e.target.value)}
                placeholder="যেমন: আকাশ, বাবু"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                লিঙ্গ (Gender)
              </label>
              <select
                value={gender}
                onChange={(e) => setGender(e.target.value)}
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                <option value="male">পুরুষ (Male)</option>
                <option value="female">নারী (Female)</option>
                <option value="other">অন্যান্য (Other)</option>
                <option value="unknown">অজানা (Unknown)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('persons.occupation')}
              </label>
              <input
                type="text"
                value={occupation}
                onChange={(e) => setOccupation(e.target.value)}
                placeholder="ব্যবসায়ী, ইঞ্জিনিয়ার, শিক্ষক..."
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                জন্মসাল (Birth Year)
              </label>
              <input
                type="number"
                min={1900}
                max={2050}
                value={birthYear}
                onChange={(e) => setBirthYear(e.target.value)}
                placeholder="যেমন: 1990"
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              {t('persons.phones')}
            </label>
            <input
              type="text"
              value={phonesStr}
              onChange={(e) => setPhonesStr(e.target.value)}
              placeholder="01711..., +88018..., 019... (কমা দিয়ে আলাদা করুন)"
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          {/* Location Cascade */}
          <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-4 dark:border-slate-800/80 dark:bg-slate-900/40">
            <div className="text-xs font-semibold text-slate-900 dark:text-white mb-2">
              {t('persons.location')}
            </div>
            <LocationPicker
              divisionId={divisionId}
              districtId={districtId}
              upazilaId={upazilaId}
              paraVillage={paraVillage}
              onChange={(loc) => {
                setDivisionId(loc.divisionId);
                setDistrictId(loc.districtId);
                setUpazilaId(loc.upazilaId);
                setParaVillage(loc.paraVillage);
              }}
            />
          </div>

          {/* Ego / Is Self Checkbox */}
          <div className="flex items-center gap-2 pt-1">
            <input
              type="checkbox"
              id="isSelfCheckbox"
              checked={isSelf}
              onChange={(e) => setIsSelf(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500 dark:border-slate-700 dark:bg-slate-900"
            />
            <label
              htmlFor="isSelfCheckbox"
              className="text-xs font-medium text-slate-700 dark:text-slate-300 cursor-pointer"
            >
              {t('persons.is_self')}
            </label>
          </div>

          {/* Actions */}
          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-100 dark:border-slate-800">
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
