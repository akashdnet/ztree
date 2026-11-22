import React from 'react';
import { useTranslation } from 'react-i18next';
import { AlertTriangle, ExternalLink } from 'lucide-react';
import type { Schemas } from '../../api/client';

export type DuplicateCandidate = Schemas['DuplicateCandidate'];

interface DuplicateWarningBannerProps {
  duplicates: DuplicateCandidate[];
}

export function DuplicateWarningBanner({ duplicates }: DuplicateWarningBannerProps): React.ReactElement | null {
  const { t } = useTranslation();

  if (!duplicates || duplicates.length === 0) {
    return null;
  }

  return (
    <div className="rounded-2xl border border-amber-300 bg-amber-50/80 p-4 dark:border-amber-700/60 dark:bg-amber-950/30">
      <div className="flex items-center gap-2 text-sm font-semibold text-amber-800 dark:text-amber-300">
        <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
        <span>{t('persons.duplicate_warning')}</span>
      </div>

      <div className="mt-3 divide-y divide-amber-200/60 dark:divide-amber-800/40">
        {duplicates.map((dup, idx) => {
          const person = dup.person;
          const scorePercent = Math.round(dup.score * 100);

          return (
            <div key={person.id || idx} className="py-2.5 first:pt-0 last:pb-0 text-xs">
              <div className="flex items-center justify-between font-medium text-slate-900 dark:text-white">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-sm">{person.full_name}</span>
                  {person.phones && person.phones.length > 0 && (
                    <span className="text-slate-500 text-[11px]">
                      ({person.phones.join(', ')})
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-3">
                  <span className="inline-flex items-center rounded-full bg-amber-200/80 px-2 py-0.5 text-[11px] font-bold text-amber-900 dark:bg-amber-900/60 dark:text-amber-200">
                    {scorePercent}% মিল
                  </span>
                  <a
                    href={`/persons/${person.id}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-blue-600 hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300 font-medium"
                  >
                    <span>{t('common.view')}</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              </div>

              {dup.reasons && dup.reasons.length > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {dup.reasons.map((reasonObj: any, rIdx: number) => {
                    const desc =
                      typeof reasonObj === 'string'
                        ? reasonObj
                        : reasonObj.desc || reasonObj.reason || JSON.stringify(reasonObj);
                    return (
                      <span
                        key={rIdx}
                        className="rounded-md bg-white/80 dark:bg-slate-900/80 border border-amber-200/60 dark:border-amber-800/40 px-2 py-0.5 text-[10px] text-slate-700 dark:text-slate-300"
                      >
                        {desc}
                      </span>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
