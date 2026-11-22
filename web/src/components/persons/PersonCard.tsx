import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { MapPin, Phone, Sparkles } from 'lucide-react';
import type { PersonResponse } from '../../api/client';

interface PersonCardProps {
  person: PersonResponse;
}

export function PersonCard({ person }: PersonCardProps): React.ReactElement {
  const { t } = useTranslation();
  const navigate = useNavigate();

  const getInitials = (name: string) => {
    if (!name) return 'P';
    const parts = name.trim().split(/\s+/);
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
    }
    return name.slice(0, 2).toUpperCase();
  };

  return (
    <div
      onClick={() => navigate(`/persons/${person.id}`)}
      className="group relative flex cursor-pointer flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-blue-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-950 dark:hover:border-blue-700/60"
    >
      <div>
        {/* Top: Avatar, Name, Ego Badge */}
        <div className="flex items-start gap-3.5">
          <div className="relative shrink-0">
            {person.photo_thumb_url ? (
              <img
                src={person.photo_thumb_url}
                alt={person.full_name}
                className="h-12 w-12 rounded-2xl object-cover ring-2 ring-slate-100 dark:ring-slate-800"
              />
            ) : (
              <div
                className={`flex h-12 w-12 items-center justify-center rounded-2xl font-bold text-sm shadow-sm ${
                  person.is_self
                    ? 'bg-amber-500 text-white ring-2 ring-amber-400'
                    : 'bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300'
                }`}
              >
                {getInitials(person.full_name)}
              </div>
            )}
            {person.is_self && (
              <div
                title="Ego"
                className="absolute -top-1 -right-1 flex h-4 w-4 items-center justify-center rounded-full bg-amber-400 text-[10px] text-amber-950 shadow-sm"
              >
                ★
              </div>
            )}
          </div>

          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5 flex-wrap">
              <h4 className="text-sm font-bold text-slate-900 group-hover:text-blue-600 dark:text-white dark:group-hover:text-blue-400 transition truncate">
                {person.full_name}
              </h4>
              {person.is_self && (
                <span className="inline-flex items-center gap-1 rounded-md bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
                  <Sparkles className="h-2.5 w-2.5" />
                  {t('profile.ego_badge')}
                </span>
              )}
            </div>

            {person.nickname && (
              <p className="text-xs text-slate-500 dark:text-slate-400">
                ({person.nickname})
              </p>
            )}

            {person.occupation && (
              <p className="text-xs font-medium text-slate-600 dark:text-slate-300 mt-0.5 truncate">
                {person.occupation}
              </p>
            )}
          </div>
        </div>

        {/* Location & Phones */}
        <div className="mt-3.5 space-y-1.5 border-t border-slate-100 dark:border-slate-800/80 pt-3 text-[11px] text-slate-500 dark:text-slate-400">
          {(person.para_village || person.upazila_name || person.district_name) && (
            <div className="flex items-center gap-1.5 truncate">
              <MapPin className="h-3 w-3 shrink-0 text-slate-400" />
              <span className="truncate">
                {person.para_village ? `${person.para_village}, ` : ''}
                {person.upazila_name ? `${person.upazila_name}, ` : ''}
                {person.district_name || person.address_detail || 'বাংলাদেশ'}
              </span>
            </div>
          )}

          {person.phones && person.phones.length > 0 && (
            <div className="flex items-center gap-1.5 truncate">
              <Phone className="h-3 w-3 shrink-0 text-slate-400" />
              <span className="truncate font-mono">{person.phones.join(', ')}</span>
            </div>
          )}
        </div>
      </div>

      {/* Footer Details */}
      <div className="mt-4 flex items-center justify-between border-t border-slate-100 dark:border-slate-800/80 pt-2.5 text-[11px] text-slate-400 dark:text-slate-500">
        <span className="flex items-center gap-1 font-mono text-[10px]">
          ID: {person.id.slice(0, 8)}...
        </span>
        <span className="text-blue-600 dark:text-blue-400 font-semibold text-xs group-hover:underline">
          {t('common.view')} →
        </span>
      </div>
    </div>
  );
}
