import React, { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  Plus,
  Pin,
  CheckCircle2,
  Trash2,
  Loader2,
  Calendar,
  DollarSign,
  ArrowUpRight,
  ArrowDownLeft,
} from 'lucide-react';
import { apiFetch, type NoteResponse } from '../../api/client';
import { AddNoteModal } from './AddNoteModal';

interface ProfileNotesTabProps {
  personId: string;
}

export function ProfileNotesTab({ personId }: ProfileNotesTabProps): React.ReactElement {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);

  const { data, isLoading, isError, refetch } = useQuery<{ items: NoteResponse[] }>({
    queryKey: ['person-notes', personId],
    queryFn: () => apiFetch<{ items: NoteResponse[] }>(`/api/v1/persons/${personId}/notes`),
  });

  const notes = data?.items || [];

  const pinMutation = useMutation({
    mutationFn: (noteId: string) =>
      apiFetch(`/api/v1/notes/${noteId}/pin`, { method: 'POST' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['person-notes', personId] });
    },
  });

  const resolveMutation = useMutation({
    mutationFn: (noteId: string) =>
      apiFetch(`/api/v1/notes/${noteId}/resolve`, { method: 'POST' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['person-notes', personId] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (noteId: string) =>
      apiFetch(`/api/v1/notes/${noteId}`, { method: 'DELETE' }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['person-notes', personId] });
    },
  });

  // Render note body with clickable mention tokens
  const renderNoteBody = (body: string) => {
    const parts = [];
    const mentionRegex = /@\[(person|institution|group):([a-f0-9-]+)\]\(([^)]+)\)/g;
    let lastIndex = 0;
    let match;

    while ((match = mentionRegex.exec(body)) !== null) {
      if (match.index > lastIndex) {
        parts.push(body.slice(lastIndex, match.index));
      }
      const [, entityType, id, name] = match;
      const href =
        entityType === 'person'
          ? `/persons/${id}`
          : entityType === 'institution'
          ? `/institutions/${id}`
          : `/groups/${id}`;

      parts.push(
        <a
          key={`${match.index}-${id}`}
          href={href}
          className="inline-flex items-center rounded bg-blue-100 px-1.5 py-0.5 text-xs font-semibold text-blue-700 hover:bg-blue-200 dark:bg-blue-950 dark:text-blue-300 dark:hover:bg-blue-900 transition"
        >
          @{name}
        </a>
      );
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < body.length) {
      parts.push(body.slice(lastIndex));
    }

    return parts;
  };

  return (
    <div className="space-y-4">
      {/* Top action row */}
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white">
          {t('profile.notes_tab')} ({notes.length})
        </h3>
        <button
          type="button"
          onClick={() => setIsAddModalOpen(true)}
          className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 transition"
        >
          <Plus className="h-4 w-4" />
          <span>{t('profile.add_note')}</span>
        </button>
      </div>

      {isLoading ? (
        <div className="flex h-36 items-center justify-center">
          <Loader2 className="h-5 w-5 animate-spin text-blue-600" />
        </div>
      ) : isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center text-xs text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          নোটসমূহ লোড করতে ব্যর্থ হয়েছে
        </div>
      ) : notes.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-8 text-center text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-400">
          কোনো নোট পাওয়া যায়নি। উপরের বাটনে ক্লিক করে প্রথম নোট যোগ করুন।
        </div>
      ) : (
        <div className="space-y-3">
          {notes.map((note) => {
            const isResolved = Boolean(note.resolved_at);
            return (
              <div
                key={note.id}
                className={`group relative rounded-2xl border p-4.5 transition ${
                  note.is_pinned
                    ? 'border-blue-300 bg-blue-50/30 dark:border-blue-900 dark:bg-blue-950/20'
                    : isResolved
                    ? 'border-slate-200 bg-slate-50/50 opacity-70 dark:border-slate-800 dark:bg-slate-900/30'
                    : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-950'
                }`}
              >
                {/* Header row: badges & actions */}
                <div className="flex items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    {/* Priority badge */}
                    <span
                      className={`inline-flex items-center rounded-lg px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                        note.priority === 'urgent'
                          ? 'bg-red-100 text-red-700 dark:bg-red-950/60 dark:text-red-300'
                          : note.priority === 'important'
                          ? 'bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300'
                          : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400'
                      }`}
                    >
                      {note.priority}
                    </span>

                    {/* Category badge */}
                    <span className="inline-flex items-center rounded-lg bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {note.category}
                    </span>

                    {/* Money amount chip */}
                    {note.amount && (
                      <span
                        className={`inline-flex items-center gap-1 rounded-lg px-2 py-0.5 text-[10px] font-bold ${
                          note.money_direction === 'given'
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                            : 'bg-blue-100 text-blue-800 dark:bg-blue-950 dark:text-blue-300'
                        }`}
                      >
                        <DollarSign className="h-3 w-3" />
                        <span>৳{Number(note.amount).toLocaleString()}</span>
                        {note.money_direction === 'given' ? (
                          <ArrowUpRight className="h-3 w-3" />
                        ) : (
                          <ArrowDownLeft className="h-3 w-3" />
                        )}
                        <span>{note.money_direction === 'given' ? 'দিয়েছি' : 'পেয়েছি'}</span>
                      </span>
                    )}

                    {/* Due date chip */}
                    {note.due_date && (
                      <span className="inline-flex items-center gap-1 rounded-lg bg-purple-100 px-2 py-0.5 text-[10px] font-medium text-purple-800 dark:bg-purple-950 dark:text-purple-300">
                        <Calendar className="h-3 w-3" />
                        <span>{note.due_date.slice(0, 10)}</span>
                      </span>
                    )}

                    {note.is_pinned && (
                      <span className="inline-flex items-center gap-1 text-[10px] font-bold text-blue-600 dark:text-blue-400">
                        <Pin className="h-3 w-3 fill-current" />
                        <span>পিন করা</span>
                      </span>
                    )}

                    {isResolved && (
                      <span className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-600 dark:text-emerald-400">
                        <CheckCircle2 className="h-3 w-3" />
                        <span>{t('feed.resolved')}</span>
                      </span>
                    )}
                  </div>

                  {/* Action buttons */}
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      onClick={() => pinMutation.mutate(note.id)}
                      title={note.is_pinned ? t('feed.unpin') : t('feed.pin')}
                      className={`rounded-lg p-1.5 transition ${
                        note.is_pinned
                          ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/60 dark:text-blue-300'
                          : 'text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                      }`}
                    >
                      <Pin className="h-3.5 w-3.5" />
                    </button>

                    <button
                      type="button"
                      onClick={() => resolveMutation.mutate(note.id)}
                      title={t('feed.resolve')}
                      className={`rounded-lg p-1.5 transition ${
                        isResolved
                          ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                          : 'text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                      }`}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        if (confirm('আপনি কি নিশ্চিত যে এই নোটটি মুছে ফেলতে চান?')) {
                          deleteMutation.mutate(note.id);
                        }
                      }}
                      title={t('common.delete')}
                      className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950/40 dark:hover:text-red-400 transition"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                {/* Note body with highlight */}
                <div className="text-xs leading-relaxed text-slate-800 dark:text-slate-200 whitespace-pre-wrap">
                  {renderNoteBody(note.body)}
                </div>

                {/* Footer metadata */}
                <div className="mt-2 text-[10px] text-slate-400 dark:text-slate-500">
                  {new Date(note.created_at).toLocaleString('bn-BD', {
                    dateStyle: 'medium',
                    timeStyle: 'short',
                  })}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Add Note Modal */}
      <AddNoteModal
        isOpen={isAddModalOpen}
        onClose={() => setIsAddModalOpen(false)}
        onSuccess={() => refetch()}
        targetType="person"
        targetId={personId}
      />
    </div>
  );
}
