import React from 'react';
import {
  MapPin,
  Users,
  Building2,
  FolderTree,
  FileText,
  Home,
  Calendar,
  Link2,
  Sparkles,
  Heart,
} from 'lucide-react';
import type { SuggestionReason } from '../../api/client';

interface ReasonChipProps {
  reason: SuggestionReason;
}

export function ReasonChip({ reason }: ReasonChipProps): React.ReactElement {
  const getIcon = () => {
    switch (reason.code) {
      case 'same_para_village':
      case 'same_upazila':
      case 'same_district':
        return <MapPin className="h-3 w-3 text-sky-600 dark:text-sky-400" />;
      case 'mutual_aa':
      case 'adamic_adar':
        return <Users className="h-3 w-3 text-indigo-600 dark:text-indigo-400" />;
      case 'same_institution_current':
      case 'institution_overlap_years':
      case 'same_designation_same_inst':
      case 'same_designation_any':
      case 'institution_time_overlap':
        return <Building2 className="h-3 w-3 text-emerald-600 dark:text-emerald-400" />;
      case 'same_family_group_tree':
        return <FolderTree className="h-3 w-3 text-purple-600 dark:text-purple-400" />;
      case 'co_mention':
        return <FileText className="h-3 w-3 text-amber-600 dark:text-amber-400" />;
      case 'same_household_signal':
        return <Home className="h-3 w-3 text-rose-600 dark:text-rose-400" />;
      case 'age_cohort':
        return <Calendar className="h-3 w-3 text-teal-600 dark:text-teal-400" />;
      case 'group_to_group_indirect':
        return <Link2 className="h-3 w-3 text-blue-600 dark:text-blue-400" />;
      case 'family_inference':
        return <Heart className="h-3 w-3 text-purple-600 dark:text-purple-400" />;
      default:
        return <Sparkles className="h-3 w-3 text-slate-500 dark:text-slate-400" />;
    }
  };

  const getEvidenceSnippet = (): string | null => {
    if (!reason.evidence) return null;
    const e = reason.evidence;
    if (e.institution_name) return String(e.institution_name);
    if (e.upazila_name) return String(e.upazila_name);
    if (e.para_village) return String(e.para_village);
    if (e.district_name) return String(e.district_name);
    if (e.overlap_years) return `${e.overlap_years} yr overlap`;
    if (e.common_neighbors_count) return `${e.common_neighbors_count} mutual`;
    if (e.notes_count) return `${e.notes_count} co-mentions`;
    if (e.address) return String(e.address).slice(0, 30);
    return null;
  };

  const snippet = getEvidenceSnippet();

  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-700 shadow-sm transition hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-300 dark:hover:bg-slate-800/80"
      title={snippet ? `${reason.label} (${snippet})` : reason.label}
    >
      {getIcon()}
      <span>{reason.label}</span>
      {snippet && (
        <span className="text-[10px] text-slate-500 dark:text-slate-400 border-l border-slate-200 dark:border-slate-700 pl-1">
          {snippet}
        </span>
      )}
      {reason.weight > 0 && (
        <span className="rounded bg-slate-200/70 px-1 py-0.2 text-[9px] font-bold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
          +{reason.weight.toFixed(1)}
        </span>
      )}
    </span>
  );
}
