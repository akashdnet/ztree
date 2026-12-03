import React, { useState, useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { X, FileText, Loader2, DollarSign, Calendar, AlertCircle } from 'lucide-react';
import { apiFetch, type NoteResponse, type PersonResponse } from '../../api/client';

interface AddNoteModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: (note: NoteResponse) => void;
  targetType: 'person' | 'institution' | 'group';
  targetId: string;
}

export function AddNoteModal({
  isOpen,
  onClose,
  onSuccess,
  targetType,
  targetId,
}: AddNoteModalProps): React.ReactElement | null {
  const { t } = useTranslation();

  const [body, setBody] = useState('');
  const [priority, setPriority] = useState<'urgent' | 'important' | 'normal'>('normal');
  const [category, setCategory] = useState<'general' | 'intel' | 'meeting' | 'money' | 'conflict'>('general');
  const [amount, setAmount] = useState<string>('');
  const [direction, setDirection] = useState<'given' | 'received'>('given');
  const [dueDate, setDueDate] = useState<string>('');

  const [mentionQuery, setMentionQuery] = useState<string | null>(null);
  const [mentionIndex, setMentionIndex] = useState<number>(-1);
  const [mentionCandidates, setMentionCandidates] = useState<PersonResponse[]>([]);
  const [isSearchingMentions, setIsSearchingMentions] = useState(false);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (isOpen) {
      setBody('');
      setPriority('normal');
      setCategory('general');
      setAmount('');
      setDirection('given');
      setDueDate('');
      setError(null);
      setMentionQuery(null);
    }
  }, [isOpen]);

  // Handle @mention search
  useEffect(() => {
    if (!mentionQuery || mentionQuery.trim().length < 1) {
      setMentionCandidates([]);
      return;
    }

    let active = true;
    setIsSearchingMentions(true);

    apiFetch<{ items: PersonResponse[] }>(`/api/v1/persons?q=${encodeURIComponent(mentionQuery)}&limit=5`)
      .then((res) => {
        if (active) {
          setMentionCandidates(res.items || []);
        }
      })
      .catch(() => {
        if (active) setMentionCandidates([]);
      })
      .finally(() => {
        if (active) setIsSearchingMentions(false);
      });

    return () => {
      active = false;
    };
  }, [mentionQuery]);

  const handleBodyChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const val = e.target.value;
    setBody(val);

    const cursorPos = e.target.selectionStart;
    const textBeforeCursor = val.slice(0, cursorPos);
    const lastAtMatch = textBeforeCursor.match(/@([^\s@]*)$/);

    if (lastAtMatch) {
      setMentionQuery(lastAtMatch[1]);
      setMentionIndex(lastAtMatch.index!);
    } else {
      setMentionQuery(null);
      setMentionIndex(-1);
    }
  };

  const handleSelectMention = (person: PersonResponse) => {
    if (mentionIndex < 0) return;
    const beforeAt = body.slice(0, mentionIndex);
    const afterMention = body.slice(mentionIndex + (mentionQuery ? mentionQuery.length + 1 : 1));
    const token = `@[person:${person.id}](${person.full_name})`;
    const updated = `${beforeAt}${token} ${afterMention}`;
    setBody(updated);
    setMentionQuery(null);
    setMentionIndex(-1);
    if (textareaRef.current) {
      textareaRef.current.focus();
    }
  };

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!body.trim()) return;

    setError(null);
    setIsSubmitting(true);

    const payload: any = {
      body: body.trim(),
      priority,
      category,
      person_id: targetType === 'person' ? targetId : null,
      institution_id: targetType === 'institution' ? targetId : null,
      group_id: targetType === 'group' ? targetId : null,
      due_date: dueDate ? `${dueDate}T00:00:00Z` : null,
    };

    if (amount && parseFloat(amount) > 0) {
      payload.amount = parseFloat(amount);
      payload.money_direction = direction;
      payload.category = 'money'; // money note rule
    }

    try {
      const res = await apiFetch<NoteResponse>('/api/v1/notes', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      onSuccess(res);
      onClose();
    } catch (err: any) {
      setError(err.message || 'নোট তৈরি করতে ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-xl max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-blue-100 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <FileText className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {t('feed.composer_placeholder')}
              </h3>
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
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs font-medium text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="relative">
            <textarea
              ref={textareaRef}
              required
              rows={4}
              value={body}
              onChange={handleBodyChange}
              placeholder="এখানে নোট লিখুন... @ দিয়ে নাম খুঁজুন"
              className="block w-full rounded-2xl border border-slate-300 bg-white p-3.5 text-xs font-medium placeholder-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />

            {/* @mention autocomplete popup */}
            {mentionQuery !== null && (
              <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-48 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
                <div className="px-2 py-1 text-[10px] font-semibold text-slate-400">
                  {isSearchingMentions ? 'খোঁজা হচ্ছে...' : 'ব্যক্তি নির্বাচন করুন (@mention)'}
                </div>
                {mentionCandidates.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => handleSelectMention(p)}
                    className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-blue-50 dark:hover:bg-blue-950/60 transition"
                  >
                    <span className="font-semibold text-slate-900 dark:text-white">
                      {p.full_name}
                    </span>
                    {p.occupation && (
                      <span className="text-[10px] text-slate-400">
                        {p.occupation}
                      </span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Priority & Category */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('feed.priority')}
              </label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value as any)}
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                <option value="normal">{t('feed.normal')} (+0h)</option>
                <option value="important">{t('feed.important')} (+48h)</option>
                <option value="urgent">{t('feed.urgent')} (+120h)</option>
              </select>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                {t('feed.category')}
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value as any)}
                className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              >
                <option value="general">{t('feed.cat_general')}</option>
                <option value="intel">{t('feed.cat_intel')}</option>
                <option value="meeting">{t('feed.cat_meeting')}</option>
                <option value="money">{t('feed.cat_money')}</option>
                <option value="conflict">{t('feed.cat_conflict')}</option>
              </select>
            </div>
          </div>

          {/* Money Section (if category is money or user wants to enter amount) */}
          {(category === 'money' || amount) && (
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-3.5 dark:border-emerald-900/40 dark:bg-emerald-950/20">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-800 dark:text-emerald-300 mb-2">
                <DollarSign className="h-3.5 w-3.5" />
                <span>টাকা লেনদেনের তথ্য</span>
              </div>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                <div>
                  <label className="block text-[11px] font-medium text-slate-600 dark:text-slate-400 mb-1">
                    {t('feed.amount')} (৳)
                  </label>
                  <input
                    type="number"
                    min={0}
                    step="0.01"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    placeholder="যেমন: 50000"
                    className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                  />
                </div>

                <div>
                  <label className="block text-[11px] font-medium text-slate-600 dark:text-slate-400 mb-1">
                    {t('feed.direction')}
                  </label>
                  <select
                    value={direction}
                    onChange={(e) => setDirection(e.target.value as any)}
                    className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
                  >
                    <option value="given">{t('feed.given')} (দিয়েছি)</option>
                    <option value="received">{t('feed.received')} (পেয়েছি)</option>
                  </select>
                </div>
              </div>
            </div>
          )}

          {/* Follow-up Due Date */}
          <div>
            <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
              <span className="flex items-center gap-1">
                <Calendar className="h-3 w-3 text-slate-400" />
                <span>{t('feed.due_date')}</span>
              </span>
            </label>
            <input
              type="date"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            />
          </div>

          {/* Actions */}
          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100 dark:border-slate-800">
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
                  <span>পোস্ট হচ্ছে...</span>
                </>
              ) : (
                <span>{t('feed.post_button')}</span>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
