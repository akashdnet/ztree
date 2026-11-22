import React from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import {
  Building2,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileText,
  Fingerprint,
  Loader2,
  RefreshCw,
  Shield,
  ShieldAlert,
  Sparkles,
  Users,
} from 'lucide-react';
import {
  apiFetch,
  type DossierEvidence,
  type DossierResponse,
  type DossierSection,
} from '../../api/client';

interface ProfileDossierTabProps {
  personId: string;
}

export function ProfileDossierTab({
  personId,
}: ProfileDossierTabProps): React.ReactElement {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const isEn = i18n.language?.startsWith('en');

  const {
    data: dossier,
    isLoading,
    isError,
  } = useQuery<DossierResponse>({
    queryKey: ['person-dossier', personId],
    queryFn: () => apiFetch<DossierResponse>(`/api/v1/intel/dossier/${personId}`),
    enabled: !!personId,
  });

  const regenMutation = useMutation({
    mutationFn: () =>
      apiFetch<DossierResponse>(`/api/v1/intel/dossier/${personId}/regenerate`, {
        method: 'POST',
      }),
    onSuccess: (data) => {
      queryClient.setQueryData(['person-dossier', personId], data);
    },
  });

  if (isLoading) {
    return (
      <div className="flex h-48 items-center justify-center">
        <div className="flex flex-col items-center gap-2 text-slate-400">
          <Loader2 className="h-6 w-6 animate-spin text-blue-600" />
          <span className="text-xs">{t('common.loading')}</span>
        </div>
      </div>
    );
  }

  if (isError || !dossier) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
        ডোসিয়ার লোড করা যায়নি।
      </div>
    );
  }

  const renderEvidenceIcon = (kind: string) => {
    switch (kind) {
      case 'note':
        return <FileText className="h-3 w-3 text-amber-500" />;
      case 'relationship':
        return <Users className="h-3 w-3 text-blue-500" />;
      case 'institution':
        return <Building2 className="h-3 w-3 text-indigo-500" />;
      case 'alert':
        return <ShieldAlert className="h-3 w-3 text-red-500" />;
      case 'metric':
        return <Sparkles className="h-3 w-3 text-purple-500" />;
      default:
        return <CheckCircle2 className="h-3 w-3 text-slate-400" />;
    }
  };

  const handleEvidenceClick = (ev: DossierEvidence) => {
    if (!ev.id) return;
    if (ev.kind === 'institution') {
      navigate(`/institutions/${ev.id}`);
    } else if (ev.kind === 'person') {
      navigate(`/persons/${ev.id}`);
    }
  };

  return (
    <div className="space-y-6">
      {/* Dossier Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm">
              <Shield className="h-4 w-4" />
            </div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              {t('intel.dossier.title')}
            </h2>
            <span
              className={`rounded-md px-2 py-0.5 text-[10px] font-bold ${
                dossier.from_cache
                  ? 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
                  : 'bg-green-100 text-green-700 dark:bg-green-950 dark:text-green-300'
              }`}
            >
              {dossier.from_cache ? t('intel.dossier.cached_badge') : t('intel.dossier.live_badge')}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-slate-400">
            <span className="flex items-center gap-1 font-mono">
              <Fingerprint className="h-3.5 w-3.5" />
              <span>SHA-1: {dossier.input_hash.substring(0, 12)}...</span>
            </span>
            <span>•</span>
            <span className="flex items-center gap-1">
              <Clock className="h-3.5 w-3.5" />
              <span>প্রস্তুত: {new Date(dossier.generated_at).toLocaleString()}</span>
            </span>
            <span>•</span>
            <span>অ্যালগো সংস্করণ: v{dossier.algo_version}</span>
          </div>
        </div>

        <button
          type="button"
          onClick={() => regenMutation.mutate()}
          disabled={regenMutation.isPending}
          className="inline-flex items-center gap-1.5 self-start sm:self-center rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-slate-800 disabled:opacity-50 dark:bg-white dark:text-slate-900 dark:hover:bg-slate-100 transition"
        >
          {regenMutation.isPending ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>রি-জেনারেট হচ্ছে...</span>
            </>
          ) : (
            <>
              <RefreshCw className="h-3.5 w-3.5" />
              <span>{t('intel.dossier.regenerate')}</span>
            </>
          )}
        </button>
      </div>

      {/* 6 Dossier Sections */}
      <div className="space-y-4">
        {dossier.sections.map((section: DossierSection, sIdx: number) => {
          const title = isEn ? section.title_en : section.title_bn;
          return (
            <div
              key={section.key}
              className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900 space-y-4"
            >
              <div className="flex items-center gap-2 border-b border-slate-100 pb-3 dark:border-slate-800">
                <span className="flex h-6 w-6 items-center justify-center rounded-full bg-slate-100 text-xs font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  {sIdx + 1}
                </span>
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  {title}
                </h3>
              </div>

              {/* Statements */}
              <div className="space-y-3">
                {section.statements.map((st) => {
                  const text = isEn ? st.text_en : st.text_bn;
                  return (
                    <div
                      key={st.key}
                      className="rounded-2xl border border-slate-100 bg-slate-50/50 p-4 dark:border-slate-800/80 dark:bg-slate-950/40 space-y-2.5"
                    >
                      <p className="text-xs leading-relaxed text-slate-800 dark:text-slate-200 font-medium">
                        {text}
                      </p>

                      {/* Evidence Chips */}
                      {st.evidence && st.evidence.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-100/80 dark:border-slate-800/60">
                          <span className="text-[10px] font-semibold text-slate-400">
                            প্রমাণ সূত্র:
                          </span>
                          {st.evidence.map((ev, eIdx) => (
                            <span
                              key={eIdx}
                              onClick={() => handleEvidenceClick(ev)}
                              title={ev.snippet || undefined}
                              className={`inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-[10px] font-medium transition ${
                                ev.id && (ev.kind === 'person' || ev.kind === 'institution')
                                  ? 'bg-blue-50 text-blue-700 hover:bg-blue-100 cursor-pointer dark:bg-blue-950 dark:text-blue-300'
                                  : 'bg-white text-slate-600 dark:bg-slate-900 dark:text-slate-300 border border-slate-200 dark:border-slate-800'
                              }`}
                            >
                              {renderEvidenceIcon(ev.kind)}
                              <span className="max-w-[260px] truncate">
                                {ev.snippet || ev.kind}
                              </span>
                              {ev.id && (ev.kind === 'person' || ev.kind === 'institution') && (
                                <ExternalLink className="h-2.5 w-2.5 opacity-60" />
                              )}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
