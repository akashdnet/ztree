import React, { useState } from 'react';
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
  Share2,
  ExternalLink,
} from 'lucide-react';
import { apiFetch, type PersonResponse } from '../../api/client';
import { PhotoUploadModal } from '../persons/PhotoUploadModal';

interface ProfileHeaderProps {
  person: PersonResponse;
  onEdit: () => void;
  onReload: () => void;
}

function formatSocialUrl(platform: string, rawUrl: string): string {
  const url = rawUrl.trim();
  if (url.startsWith('http://') || url.startsWith('https://')) {
    return url;
  }
  const cleanHandle = url.replace(/^@/, '');
  const p = platform.toLowerCase();
  if (p === 'facebook') {
    if (url.includes('facebook.com') || url.includes('fb.com')) {
      return `https://${url}`;
    }
    return `https://facebook.com/${cleanHandle}`;
  }
  if (p === 'twitter' || p === 'x') {
    if (url.includes('twitter.com') || url.includes('x.com')) {
      return `https://${url}`;
    }
    return `https://x.com/${cleanHandle}`;
  }
  if (p === 'linkedin') {
    if (url.includes('linkedin.com')) {
      return `https://${url}`;
    }
    return `https://linkedin.com/in/${cleanHandle}`;
  }
  if (p === 'instagram') {
    if (url.includes('instagram.com')) {
      return `https://${url}`;
    }
    return `https://instagram.com/${cleanHandle}`;
  }
  if (p === 'youtube') {
    if (url.includes('youtube.com')) {
      return `https://${url}`;
    }
    return `https://youtube.com/@${cleanHandle}`;
  }
  if (p === 'github') {
    if (url.includes('github.com')) {
      return `https://${url}`;
    }
    return `https://github.com/${cleanHandle}`;
  }
  if (p === 'whatsapp') {
    const cleanPhone = url.replace(/[^0-9]/g, '');
    return `https://wa.me/${cleanPhone}`;
  }
  if (p === 'telegram') {
    if (url.includes('t.me')) {
      return `https://${url}`;
    }
    return `https://t.me/${cleanHandle}`;
  }
  return `https://${url}`;
}

function getPlatformBadgeStyle(platform: string): string {
  const p = platform.toLowerCase();
  switch (p) {
    case 'facebook':
      return 'bg-blue-50 text-blue-700 border-blue-200 hover:bg-blue-100 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800';
    case 'linkedin':
      return 'bg-sky-50 text-sky-700 border-sky-200 hover:bg-sky-100 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800';
    case 'twitter':
    case 'x':
      return 'bg-slate-100 text-slate-800 border-slate-300 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700';
    case 'whatsapp':
      return 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800';
    case 'instagram':
      return 'bg-pink-50 text-pink-700 border-pink-200 hover:bg-pink-100 dark:bg-pink-950/60 dark:text-pink-300 dark:border-pink-800';
    case 'youtube':
      return 'bg-red-50 text-red-700 border-red-200 hover:bg-red-100 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800';
    case 'telegram':
      return 'bg-cyan-50 text-cyan-700 border-cyan-200 hover:bg-cyan-100 dark:bg-cyan-950/60 dark:text-cyan-300 dark:border-cyan-800';
    case 'github':
      return 'bg-slate-200 text-slate-900 border-slate-300 hover:bg-slate-300 dark:bg-slate-800 dark:text-slate-100 dark:border-slate-700';
    default:
      return 'bg-slate-100 text-slate-700 border-slate-200 hover:bg-blue-50 hover:text-blue-600 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700';
  }
}

export function ProfileHeader({
  person,
  onEdit,
  onReload,
}: ProfileHeaderProps): React.ReactElement {
  const { t } = useTranslation();

  const [isPhotoModalOpen, setIsPhotoModalOpen] = useState(false);
  const [isSettingSelf, setIsSettingSelf] = useState(false);
  const [headerError, setHeaderError] = useState<string | null>(null);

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

            <button
              type="button"
              onClick={() => setIsPhotoModalOpen(true)}
              title={t('persons.upload_photo')}
              className="absolute -bottom-2 -right-2 flex h-8 w-8 items-center justify-center rounded-xl bg-white text-slate-700 shadow-md ring-1 ring-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-200 dark:ring-slate-700 transition"
            >
              <Camera className="h-4 w-4" />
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

              {/* Social Profiles */}
              {(() => {
                const links: { platform: string; url: string; label?: string }[] = [];
                if (Array.isArray(person.social_profiles)) {
                  person.social_profiles.forEach((s: any) => {
                    if (s && (s.url || s.link)) {
                      links.push({
                        platform: s.platform || 'link',
                        url: s.url || s.link,
                        label: s.label || undefined,
                      });
                    }
                  });
                } else if (person.social_profiles && typeof person.social_profiles === 'object') {
                  Object.entries(person.social_profiles).forEach(([platform, url]) => {
                    if (url && typeof url === 'string' && url.trim()) {
                      links.push({
                        platform,
                        url: url.trim(),
                      });
                    }
                  });
                }

                if (links.length === 0) return null;

                return (
                  <div className="flex flex-wrap items-center gap-2 pt-0.5">
                    {links.map((item, idx) => {
                      const displayTitle = item.label
                        ? `${item.platform} (${item.label})`
                        : item.platform;
                      const formattedHref = formatSocialUrl(item.platform, item.url);
                      const badgeStyle = getPlatformBadgeStyle(item.platform);

                      return (
                        <a
                          key={`${item.platform}-${idx}`}
                          href={formattedHref}
                          target="_blank"
                          rel="noopener noreferrer"
                          className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1 text-xs font-semibold shadow-xs transition ${badgeStyle}`}
                          title={`${displayTitle} — ${formattedHref}`}
                        >
                          <Share2 className="h-3 w-3 opacity-70" />
                          <span className="capitalize">{displayTitle}</span>
                          <ExternalLink className="h-2.5 w-2.5 opacity-60" />
                        </a>
                      );
                    })}
                  </div>
                );
              })()}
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

      {/* Photo Upload Modal */}
      <PhotoUploadModal
        isOpen={isPhotoModalOpen}
        personId={person.id}
        personName={person.full_name}
        currentPhotoUrl={person.photo_url || person.photo_thumb_url}
        onClose={() => setIsPhotoModalOpen(false)}
        onSuccess={() => onReload()}
      />
    </div>
  );
}
