import React from 'react';
import { useTranslation } from 'react-i18next';
import {
  User,
  Sparkles,
  Heart,
  Network,
  FolderTree,
  X,
  Plus,
  ArrowRight,
} from 'lucide-react';
import type { SuggestionEnvelope } from '../../api/client';
import { ReasonChip } from './ReasonChip';

interface SuggestionCardProps {
  suggestion: SuggestionEnvelope;
  onDismiss?: (key: string, kind: string) => void;
  onAddRelationship?: (suggestion: SuggestionEnvelope) => void;
  onAddToGroup?: (suggestion: SuggestionEnvelope) => void;
  isDismissing?: boolean;
}

export function SuggestionCard({
  suggestion,
  onDismiss,
  onAddRelationship,
  onAddToGroup,
  isDismissing = false,
}: SuggestionCardProps): React.ReactElement {
  const { i18n } = useTranslation();
  const isBn = !i18n.language.startsWith('en');

  const { kind, score, confidence, candidate, reasons } = suggestion;

  const confPercent = Math.min(100, Math.max(0, Math.round(confidence * 100)));

  const getConfColor = () => {
    if (confPercent >= 75) return 'text-emerald-700 bg-emerald-50 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-400 dark:border-emerald-800';
    if (confPercent >= 50) return 'text-blue-700 bg-blue-50 border-blue-200 dark:bg-blue-950/40 dark:text-blue-400 dark:border-blue-800';
    return 'text-amber-700 bg-amber-50 border-amber-200 dark:bg-amber-950/40 dark:text-amber-400 dark:border-amber-800';
  };

  const getKindBadge = () => {
    switch (kind) {
      case 'family_inference':
        return (
          <span className="inline-flex items-center gap-1 rounded-md bg-purple-100 px-2 py-0.5 text-[10px] font-bold text-purple-700 dark:bg-purple-950 dark:text-purple-300">
            <Heart className="h-3 w-3" />
            <span>{isBn ? 'পারিবারিক অনুমান' : 'Family Inference'}</span>
          </span>
        );
      case 'secret_link':
        return (
          <span className="inline-flex items-center gap-1 rounded-md bg-indigo-100 px-2 py-0.5 text-[10px] font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
            <Sparkles className="h-3 w-3" />
            <span>{isBn ? 'গোপন সংযোগ পূর্বাভাস' : 'Secret Link Prediction'}</span>
          </span>
        );
      case 'group_member':
        return (
          <span className="inline-flex items-center gap-1 rounded-md bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
            <FolderTree className="h-3 w-3" />
            <span>{isBn ? 'সম্ভাব্য সদস্য' : 'Suggested Member'}</span>
          </span>
        );
      case 'person_group':
        return (
          <span className="inline-flex items-center gap-1 rounded-md bg-sky-100 px-2 py-0.5 text-[10px] font-bold text-sky-700 dark:bg-sky-950 dark:text-sky-300">
            <FolderTree className="h-3 w-3" />
            <span>{isBn ? 'সম্ভাব্য গ্রুপ' : 'Suggested Group'}</span>
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-md bg-blue-100 px-2 py-0.5 text-[10px] font-bold text-blue-700 dark:bg-blue-950 dark:text-blue-300">
            <Network className="h-3 w-3" />
            <span>{isBn ? 'প্রোফাইল পরামর্শ' : 'Profile Suggestion'}</span>
          </span>
        );
    }
  };

  const candidateName = candidate?.full_name || candidate?.name || (isBn ? 'অজ্ঞাত প্রার্থী' : 'Unknown Candidate');
  const candidateOccupation = candidate?.occupation;
  const candidateLocation = candidate?.address_detail || candidate?.upazila_name || candidate?.district_name;

  return (
    <div className="relative flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:shadow-md dark:border-slate-800 dark:bg-slate-950">
      {/* Top Header */}
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            {getKindBadge()}
            {candidate?.predicted_category && (
              <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-400 capitalize">
                {candidate.predicted_category}
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center rounded-lg border px-2 py-0.5 text-[10px] font-bold ${getConfColor()}`}
              title={`${score.toFixed(2)} score`}
            >
              {confPercent}% {isBn ? 'নিশ্চয়তা' : 'confidence'}
            </span>
            {suggestion.dismissible && onDismiss && (
              <button
                type="button"
                onClick={() => onDismiss(suggestion.key, suggestion.kind)}
                disabled={isDismissing}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-200 transition"
                title={isBn ? 'বাদ দিন' : 'Dismiss suggestion'}
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        {/* Candidate Profile Info */}
        <div className="mt-3 flex items-center gap-3">
          {candidate?.photo_thumb_url ? (
            <img
              src={candidate.photo_thumb_url}
              alt={candidateName}
              className="h-11 w-11 rounded-full object-cover border border-slate-200 dark:border-slate-700"
            />
          ) : (
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
              <User className="h-5 w-5" />
            </div>
          )}

          <div className="min-w-0 flex-1">
            <h4 className="truncate text-sm font-bold text-slate-900 dark:text-white">
              {candidateName}
            </h4>
            <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500 dark:text-slate-400">
              {candidateOccupation && <span>{candidateOccupation}</span>}
              {candidateOccupation && candidateLocation && <span>•</span>}
              {candidateLocation && <span className="truncate">{candidateLocation}</span>}
            </div>
          </div>
        </div>

        {/* Family Inferred Role Banner */}
        {kind === 'family_inference' && candidate?.inferred_type && (
          <div className="mt-3 rounded-xl bg-purple-50 p-2.5 dark:bg-purple-950/40 border border-purple-200 dark:border-purple-900/50">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-purple-900 dark:text-purple-300">
                {isBn ? 'সম্ভাব্য সম্পর্ক:' : 'Inferred Relationship:'}{' '}
                <span className="underline font-black">{candidate.relation_label || candidate.inferred_type}</span>
              </span>
              <span className="text-[10px] font-semibold text-purple-700 dark:text-purple-400">
                {candidate.inferred_type}
              </span>
            </div>
            {candidate.path && (
              <p className="mt-1 text-[11px] text-purple-700 dark:text-purple-400">
                {isBn ? 'কারণ:' : 'Basis:'} {candidate.path}
              </p>
            )}
          </div>
        )}

        {/* Reasons Chips List */}
        {reasons && reasons.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {reasons.map((r, idx) => (
              <ReasonChip key={`${r.code}-${idx}`} reason={r} />
            ))}
          </div>
        )}
      </div>

      {/* Bottom Actions */}
      <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800/80">
        <div>
          {candidate?.id && (
            <a
              href={`/persons/${candidate.id}`}
              className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white transition"
            >
              <span>{isBn ? 'প্রোফাইল দেখুন' : 'View Profile'}</span>
              <ArrowRight className="h-3 w-3" />
            </a>
          )}
        </div>

        <div className="flex items-center gap-2">
          {kind === 'group_member' || kind === 'person_group' ? (
            onAddToGroup && (
              <button
                type="button"
                onClick={() => onAddToGroup(suggestion)}
                className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-emerald-700 transition"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>{isBn ? 'গ্রুপে যুক্ত করুন' : 'Add to Group'}</span>
              </button>
            )
          ) : (
            onAddRelationship && (
              <button
                type="button"
                onClick={() => onAddRelationship(suggestion)}
                className="inline-flex items-center gap-1 rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>{isBn ? 'সম্পর্ক যুক্ত করুন' : 'Add Relationship'}</span>
              </button>
            )
          )}
        </div>
      </div>
    </div>
  );
}
