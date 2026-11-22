import React, { useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import {
  MapPin,
  Phone,
  Edit3,
  Camera,
  Sparkles,
  ShieldAlert,
  Loader2,
  Calendar,
  Briefcase,
} from 'lucide-react';
import { apiFetch, type PersonResponse } from '../../api/client';

interface ProfileHeaderProps {
  person: PersonResponse;
  onEdit: () => void;
  onReload: () => void;
}

export function ProfileHeader({
  person,
  onEdit,
  onReload,
}: ProfileHeaderProps): React.ReactElement {
  const { t } = useTranslation();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [isUploadingPhoto, setIsUploadingPhoto] = useState(false);
  const [isSettingSelf, setIsSettingSelf] = useState(false);
  const [headerError, setHeaderError] = useState<string | null>(null);

  const handlePhotoUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setHeaderError(null);
    setIsUploadingPhoto(true);

    const formData = new FormData();
    formData.append('file', file);

    try {
      await apiFetch(`/api/v1/persons/${person.id}/photo`, {
        method: 'POST',
        body: formData,
      });
      onReload();
    } catch (err: any) {
      setHeaderError(err.message || 'ছবি আপলোড করতে ব্যর্থ হয়েছে');
    } finally {
      setIsUploadingPhoto(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleSetSelf = async () => {
    if (!confirm('আপনি কি এই ব্যক্তিকে আপনার নিজের নোড (Ego) হিসেবে নির্ধারণ করতে চান?')) {
      return;
    }

    setHeaderError(null);
    setIsSettingSelf(true);

    try {
      await apiFetch(`/api/v1/persons/${person.id}/set-self`, {
        method: 'POST',
      });
      onReload();
    } catch (err: any) {
      setHeaderError(err.message || 'Ego নির্ধারণ ব্যর্থ হয়েছে');
    } finally {
      setIsSettingSelf(false);
    }
  };

  return (
    <div className="relative rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-950 sm:p-8">
      {headerError && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{headerError}</span>
        </div>
      )}

      <div className="flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
        {/* Left: Avatar & Info */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:gap-6">
          {/* Avatar with Photo Upload */}
          <div className="relative self-center sm:self-start group shrink-0">
            {person.photo_url || person.photo_thumb_url ? (
              <img
                src={person.photo_url || person.photo_thumb_url || ''}
                alt={person.full_name}
                className={`h-24 w-24 rounded-3xl object-cover ring-4 shadow-md ${
                  person.is_self ? 'ring-amber-400' : 'ring-slate-100 dark:ring-slate-800'
                }`}
              />
            ) : (
              <div
                className={`flex h-24 w-24 items-center justify-center rounded-3xl text-2xl font-black shadow-md ${
                  person.is_self
                    ? 'bg-amber-500 text-white ring-4 ring-amber-400'
                    : 'bg-blue-600 text-white ring-4 ring-blue-100 dark:ring-blue-950'
                }`}
              >
                {person.full_name.slice(0, 2).toUpperCase()}
              </div>
            )}

            {/* Hidden file input for photo */}
            <input
              type="file"
              ref={fileInputRef}
              accept="image/jpeg,image/png,image/webp"
              onChange={handlePhotoUpload}
              className="hidden"
            />

            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={isUploadingPhoto}
              title={t('persons.upload_photo')}
              className="absolute -bottom-2 -right-2 flex h-8 w-8 items-center justify-center rounded-xl bg-white text-slate-700 shadow-md ring-1 ring-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-200 dark:ring-slate-700 transition"
            >
              {isUploadingPhoto ? (
                <Loader2 className="h-4 w-4 animate-spin text-blue-600" />
              ) : (
                <Camera className="h-4 w-4" />
              )}
            </button>
          </div>

          {/* Details */}
          <div className="space-y-2 text-center sm:text-left">
            <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2">
              <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
                {person.full_name}
              </h1>

              {person.is_self && (
                <span className="inline-flex items-center gap-1 rounded-lg bg-amber-100 px-2.5 py-1 text-xs font-bold text-amber-900 dark:bg-amber-950/70 dark:text-amber-300">
                  <Sparkles className="h-3 w-3" />
                  <span>{t('profile.ego_badge')}</span>
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2 text-xs text-slate-500 dark:text-slate-400">
              {person.nickname && (
                <span className="font-medium text-slate-700 dark:text-slate-300">
                  ডাকনাম: {person.nickname}
                </span>
              )}
              {person.occupation && (
                <span className="flex items-center gap-1 font-semibold text-slate-700 dark:text-slate-200">
                  <Briefcase className="h-3 w-3 text-slate-400" />
                  {person.occupation}
                </span>
              )}
              {person.birth_year && (
                <span className="flex items-center gap-1">
                  <Calendar className="h-3 w-3 text-slate-400" />
                  {person.birth_year}
                </span>
              )}
            </div>

            {/* Location & Contact row */}
            <div className="flex flex-wrap items-center justify-center sm:justify-start gap-4 pt-1 text-xs text-slate-600 dark:text-slate-300">
              {(person.para_village || person.upazila_name || person.district_name) && (
                <div className="flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5 text-blue-500" />
                  <span>
                    {person.para_village ? `${person.para_village}, ` : ''}
                    {person.upazila_name ? `${person.upazila_name}, ` : ''}
                    {person.district_name || 'বাংলাদেশ'}
                  </span>
                </div>
              )}

              {person.phones && person.phones.length > 0 && (
                <div className="flex items-center gap-1">
                  <Phone className="h-3.5 w-3.5 text-emerald-500" />
                  <span className="font-mono">{person.phones.join(', ')}</span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right Actions */}
        <div className="flex items-center justify-center sm:justify-end gap-2.5 self-center sm:self-start">
          {!person.is_self && (
            <button
              type="button"
              onClick={handleSetSelf}
              disabled={isSettingSelf}
              className="flex items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100 dark:border-amber-800/80 dark:bg-amber-950/40 dark:text-amber-300 transition"
            >
              {isSettingSelf ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              <span>{t('persons.set_as_self')}</span>
            </button>
          )}

          <button
            type="button"
            onClick={onEdit}
            className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 transition"
          >
            <Edit3 className="h-3.5 w-3.5" />
            <span>{t('common.edit')}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
