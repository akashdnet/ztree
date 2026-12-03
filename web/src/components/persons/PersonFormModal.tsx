import React, { useState, useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { X, UserPlus, Loader2, Save, Plus, Trash2 } from 'lucide-react';
import { apiFetch, type PersonResponse } from '../../api/client';
import { LocationPicker } from '../common/LocationPicker';
import { DuplicateWarningBanner, type DuplicateCandidate } from './DuplicateWarningBanner';

interface SocialLinkEntry {
  platform: string;
  url: string;
  label?: string;
}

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
  const [socialLinks, setSocialLinks] = useState<SocialLinkEntry[]>([]);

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
      if (initialData.social_profiles) {
        if (Array.isArray(initialData.social_profiles)) {
          setSocialLinks(
            initialData.social_profiles.map((s: any) => ({
              platform: s.platform || 'facebook',
              url: s.url || s.link || '',
              label: s.label || '',
            }))
          );
        } else if (typeof initialData.social_profiles === 'object') {
          setSocialLinks(
            Object.entries(initialData.social_profiles).map(([platform, url]) => ({
              platform,
              url: String(url || ''),
              label: '',
            }))
          );
        } else {
          setSocialLinks([]);
        }
      } else {
        setSocialLinks([]);
      }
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
      setSocialLinks([]);
    }
    setDuplicates([]);
    setError(null);
  }, [initialData, isOpen]);

  const handleAddSocialLink = (platform: string = 'facebook') => {
    setSocialLinks((prev) => [...prev, { platform, url: '', label: '' }]);
  };

  const handleAddFbAccount = () => {
    setSocialLinks((prev) => {
      const fbCount = prev.filter((l) => l.platform === 'facebook').length;
      const defaultLabel =
        fbCount === 0
          ? 'মেইন ফেসবুক'
          : fbCount === 1
          ? '২য় ফেসবুক'
          : `${fbCount + 1}তম ফেসবুক`;
      return [...prev, { platform: 'facebook', url: '', label: defaultLabel }];
    });
  };

  const handleUpdateSocialLink = (index: number, field: keyof SocialLinkEntry, val: string) => {
    setSocialLinks((prev) => {
      const updated = [...prev];
      updated[index] = { ...updated[index], [field]: val };
      return updated;
    });
  };

  const handleRemoveSocialLink = (index: number) => {
    setSocialLinks((prev) => prev.filter((_, idx) => idx !== index));
  };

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

    const validSocialProfiles = socialLinks
      .filter((item) => item.url.trim().length > 0)
      .map((item) => ({
        platform: item.platform.trim() || 'facebook',
        url: item.url.trim(),
        label: item.label?.trim() || undefined,
      }));

    const payload: any = {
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
      social_profiles: validSocialProfiles,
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
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 flex w-full max-w-2xl max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] flex-col rounded-2xl sm:rounded-3xl border border-slate-200 bg-white shadow-2xl dark:border-slate-800 dark:bg-slate-950 overflow-hidden">
        {/* Header (always pinned at top on mobile) */}
        <div className="shrink-0 flex items-center justify-between gap-2 px-4 py-3.5 sm:px-8 sm:pt-7 sm:pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="flex h-9 w-9 sm:h-10 sm:w-10 shrink-0 items-center justify-center rounded-2xl bg-blue-100 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <UserPlus className="h-4 w-4 sm:h-5 sm:w-5" />
            </div>
            <div className="min-w-0">
              <h3 className="text-base sm:text-lg font-bold text-slate-900 dark:text-white truncate">
                {initialData ? t('common.edit') : t('persons.add_person')}
              </h3>
              <p className="text-[11px] sm:text-xs text-slate-500 dark:text-slate-400 truncate">
                {t('persons.subtitle')}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('common.close')}
            className="shrink-0 rounded-xl p-2 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-4 py-4 sm:px-8 sm:pb-8 sm:pt-4">
          {error && (
            <div className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
              {error}
            </div>
          )}

          {/* Live Duplicate Warning */}
          {duplicates.length > 0 && (
            <div className="mb-4">
              <DuplicateWarningBanner duplicates={duplicates} />
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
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
                  className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 sm:py-2 text-sm sm:text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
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
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 sm:py-2 text-sm sm:text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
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
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 sm:py-2 text-sm sm:text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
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
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 sm:py-2 text-sm sm:text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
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
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 sm:py-2 text-sm sm:text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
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
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 sm:py-2 text-sm sm:text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          {/* Social Profiles - Unlimited Multi-Account List */}
          <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-3 sm:p-4 dark:border-slate-800/80 dark:bg-slate-900/40 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-xs font-semibold text-slate-900 dark:text-white flex flex-wrap items-center gap-2">
                  <span>সামাজিক প্রোফাইল ও লিংক (Social Profiles)</span>
                  {socialLinks.length > 0 && (
                    <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
                      {socialLinks.length}টি লিংক
                    </span>
                  )}
                </div>
                <div className="text-[11px] text-slate-500 dark:text-slate-400">
                  এক ব্যক্তির ১০টি ফেসবুক বা একাধিক যেকোনো সোশ্যাল অ্যাকাউন্ট ইচ্ছেমতো লেবেলসহ যোগ করতে পারবেন।
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleAddFbAccount}
                  className="inline-flex items-center gap-1 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 shadow-sm transition"
                  title="আরেকটি ফেসবুক অ্যাকাউন্ট যোগ করুন"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>+ ফেসবুক যোগ করুন</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleAddSocialLink('other')}
                  className="inline-flex items-center gap-1 rounded-xl bg-slate-200/80 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-300 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700 transition"
                  title="অন্যান্য প্ল্যাটফর্ম লিংক যোগ করুন"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>+ অন্য লিংক</span>
                </button>
              </div>
            </div>

            {socialLinks.length === 0 ? (
              <div className="text-center py-4 px-2 text-xs text-slate-400 rounded-xl border border-dashed border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950">
                কোনো সোশ্যাল লিংক যোগ করা নেই। &quot;+ ফেসবুক যোগ করুন&quot; বা &quot;+ অন্য লিংক&quot; বাটনে ক্লিক করে ইচ্ছেমতো লিংক যুক্ত করুন।
              </div>
            ) : (
              <div className="space-y-2.5">
                {socialLinks.map((link, idx) => (
                  <div
                    key={idx}
                    className="grid grid-cols-1 sm:grid-cols-12 items-center gap-2 rounded-xl bg-white p-2.5 border border-slate-200 dark:border-slate-700 dark:bg-slate-950 shadow-sm"
                  >
                    <div className="sm:col-span-3 flex items-center gap-2">
                      <span className="text-[11px] font-bold text-slate-400 w-4 text-center shrink-0">
                        {idx + 1}.
                      </span>
                      <select
                        value={link.platform}
                        onChange={(e) => handleUpdateSocialLink(idx, 'platform', e.target.value)}
                        className="w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2.5 py-2 sm:py-1.5 text-sm sm:text-xs font-medium focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      >
                        <option value="facebook">Facebook</option>
                        <option value="linkedin">LinkedIn</option>
                        <option value="twitter">X / Twitter</option>
                        <option value="whatsapp">WhatsApp</option>
                        <option value="telegram">Telegram</option>
                        <option value="instagram">Instagram</option>
                        <option value="youtube">YouTube</option>
                        <option value="tiktok">TikTok</option>
                        <option value="github">GitHub</option>
                        <option value="website">Website</option>
                        <option value="other">Other</option>
                      </select>
                      <button
                        type="button"
                        onClick={() => handleRemoveSocialLink(idx)}
                        title="মুছে ফেলুন"
                        className="sm:hidden p-1.5 rounded-lg text-slate-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-950/40 transition shrink-0"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>

                    <input
                      type="text"
                      value={link.label || ''}
                      onChange={(e) => handleUpdateSocialLink(idx, 'label', e.target.value)}
                      placeholder="লেবেল (যেমন: মেইন আইডি, ২য় আইডি)"
                      className="sm:col-span-4 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2.5 py-2 sm:py-1.5 text-sm sm:text-xs placeholder-slate-400 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                    />

                    <div className="sm:col-span-5 flex items-center gap-2 min-w-0">
                      <input
                        type="text"
                        value={link.url}
                        onChange={(e) => handleUpdateSocialLink(idx, 'url', e.target.value)}
                        placeholder="লিংক বা ইউজারনেম"
                        className="flex-1 w-full min-w-0 rounded-lg border border-slate-300 bg-white px-2.5 py-2 sm:py-1.5 text-sm sm:text-xs placeholder-slate-400 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                      />

                      <button
                        type="button"
                        onClick={() => handleRemoveSocialLink(idx)}
                        title="মুছে ফেলুন"
                        className="hidden sm:inline-flex p-1.5 rounded-lg text-slate-400 hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-950/40 transition shrink-0"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))}

                <div className="flex flex-wrap items-center justify-center gap-3 pt-2 text-xs">
                  <button
                    type="button"
                    onClick={handleAddFbAccount}
                    className="inline-flex items-center gap-1 font-semibold text-blue-600 hover:underline dark:text-blue-400"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>আরেকটি ফেসবুক যোগ করুন</span>
                  </button>
                  <span className="text-slate-300 dark:text-slate-700">|</span>
                  <button
                    type="button"
                    onClick={() => handleAddSocialLink('other')}
                    className="inline-flex items-center gap-1 font-semibold text-slate-600 hover:underline dark:text-slate-400"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>অন্য সোশ্যাল লিংক যোগ করুন</span>
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Location Cascade */}
          <div className="rounded-2xl border border-slate-100 bg-slate-50/70 p-3 sm:p-4 dark:border-slate-800/80 dark:bg-slate-900/40">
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
    </div>
  );
}
