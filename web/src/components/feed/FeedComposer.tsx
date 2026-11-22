import React, { useState, useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import {
  Send,
  Loader2,
  DollarSign,
  Calendar,
  Search,
  User,
  AlertCircle,
  PlusCircle,
} from 'lucide-react';
import { apiFetch, type PersonResponse, type NoteResponse } from '../../api/client';

interface FeedComposerProps {
  onSuccess: (note: NoteResponse) => void;
}

export function FeedComposer({ onSuccess }: FeedComposerProps): React.ReactElement {
  const { t } = useTranslation();

  const [selectedPerson, setSelectedPerson] = useState<PersonResponse | null>(null);
  const [personQuery, setPersonQuery] = useState('');
  const [personCandidates, setPersonCandidates] = useState<PersonResponse[]>([]);
  const [isSearchingPerson, setIsSearchingPerson] = useState(false);

  const [body, setBody] = useState('');
  const [priority, setPriority] = useState<'normal' | 'important' | 'urgent'>('normal');
  const [category, setCategory] = useState<string>('general');
  const [amount, setAmount] = useState<string>('');
  const [direction, setDirection] = useState<'given' | 'received'>('given');
  const [dueDate, setDueDate] = useState<string>('');

  const [mentionQuery, setMentionQuery] = useState<string | null>(null);
  const [mentionIndex, setMentionIndex] = useState<number>(-1);
  const [mentionCandidates, setMentionCandidates] = useState<PersonResponse[]>([]);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Search target person
  useEffect(() => {
    if (!personQuery || personQuery.trim().length < 1 || selectedPerson) {
      setPersonCandidates([]);
      return;
    }

    let active = true;
    setIsSearchingPerson(true);

    apiFetch<{ items: PersonResponse[] }>(
      `/api/v1/persons?q=${encodeURIComponent(personQuery)}&limit=5`
    )
      .then((res) => {
        if (active) setPersonCandidates(res.items || []);
      })
      .catch(() => {
        if (active) setPersonCandidates([]);
      })
      .finally(() => {
        if (active) setIsSearchingPerson(false);
      });

    return () => {
      active = false;
    };
  }, [personQuery, selectedPerson]);

  // Handle @mention search inside body
  useEffect(() => {
    if (!mentionQuery || mentionQuery.trim().length < 1) {
      setMentionCandidates([]);
      return;
    }

    let active = true;
    apiFetch<{ items: PersonResponse[] }>(
      `/api/v1/persons?q=${encodeURIComponent(mentionQuery)}&limit=5`
    )
      .then((res) => {
        if (active) setMentionCandidates(res.items || []);
      })
      .catch(() => {
        if (active) setMentionCandidates([]);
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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedPerson) {
      setError('নোট কার উদ্দেশ্যে লেখা তা নির্বাচন করুন');
      return;
    }
    if (!body.trim()) {
      setError('নোটের বিবরণ লিখুন');
      return;
    }

    setError(null);
    setIsSubmitting(true);

    const payload: any = {
      person_id: selectedPerson.id,
      body: body.trim(),
      priority,
      category,
      due_date: dueDate ? `${dueDate}T00:00:00Z` : null,
    };

    if (amount && parseFloat(amount) > 0) {
      payload.amount = parseFloat(amount);
      payload.money_direction = direction;
      payload.category = 'money';
    }

    try {
      const res = await apiFetch<NoteResponse>('/api/v1/notes', {
        method: 'POST',
        body: JSON.stringify(payload),
      });

      // Clear composer
      setBody('');
      setAmount('');
      setDueDate('');
      setPriority('normal');
      setCategory('general');
      onSuccess(res);
    } catch (err: any) {
      setError(err.message || 'নোট পোস্ট ব্যর্থ হয়েছে');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-950 sm:p-6">
      <div className="flex items-center gap-2 mb-3">
        <PlusCircle className="h-4 w-4 text-blue-600" />
        <h3 className="text-xs font-bold text-slate-900 dark:text-white uppercase tracking-wider">
          নতুন নোট ও আপডেট পোস্ট করুন
        </h3>
      </div>

      {error && (
        <div className="mb-3 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 p-2.5 text-xs font-medium text-red-600 dark:border-red-900/40 dark:bg-red-950/30 dark:text-red-400">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-3">
        {/* Target selector */}
        <div className="relative">
          {selectedPerson ? (
            <div className="flex items-center justify-between rounded-xl border border-blue-200 bg-blue-50/60 px-3 py-2 dark:border-blue-900/50 dark:bg-blue-950/30">
              <div className="flex items-center gap-2 text-xs font-bold text-blue-900 dark:text-blue-300">
                <User className="h-3.5 w-3.5 text-blue-600" />
                <span>{selectedPerson.full_name}</span>
                {selectedPerson.occupation && (
                  <span className="text-[11px] font-normal text-slate-500">
                    ({selectedPerson.occupation})
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={() => {
                  setSelectedPerson(null);
                  setPersonQuery('');
                }}
                className="text-[11px] font-semibold text-blue-600 hover:underline dark:text-blue-400"
              >
                পরিবর্তন
              </button>
            </div>
          ) : (
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={personQuery}
                onChange={(e) => setPersonQuery(e.target.value)}
                placeholder="ব্যক্তি নির্বাচন করুন (নাম বা ফোন খুঁজুন)... *"
                className="block w-full rounded-xl border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs placeholder-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-800 dark:bg-slate-900 dark:text-white"
              />
              {isSearchingPerson && (
                <div className="absolute right-3 top-2.5">
                  <Loader2 className="h-3.5 w-3.5 animate-spin text-slate-400" />
                </div>
              )}

              {personCandidates.length > 0 && (
                <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-48 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
                  {personCandidates.map((p) => (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => {
                        setSelectedPerson(p);
                        setPersonQuery('');
                        setPersonCandidates([]);
                      }}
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
          )}
        </div>

        {/* Note body with @mention autocomplete */}
        <div className="relative">
          <textarea
            ref={textareaRef}
            rows={3}
            value={body}
            onChange={handleBodyChange}
            placeholder={t('feed.composer_placeholder')}
            className="block w-full rounded-2xl border border-slate-200 bg-slate-50 p-3 text-xs placeholder-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 dark:border-slate-800 dark:bg-slate-900 dark:text-white"
          />

          {mentionQuery !== null && (
            <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-40 overflow-y-auto rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl dark:border-slate-800 dark:bg-slate-900">
              <div className="px-2 py-1 text-[10px] font-semibold text-slate-400">
                ব্যক্তি নির্বাচন করুন (@mention)
              </div>
              {mentionCandidates.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => handleSelectMention(p)}
                  className="flex w-full items-center justify-between rounded-lg px-2 py-1 text-left text-xs hover:bg-blue-50 dark:hover:bg-blue-950/60 transition"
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

        {/* Priority & Category chips */}
        <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
          {/* Priority chips */}
          <div className="flex items-center gap-1">
            {(['normal', 'important', 'urgent'] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPriority(p)}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-bold uppercase transition ${
                  priority === p
                    ? p === 'urgent'
                      ? 'bg-red-600 text-white shadow-sm'
                      : p === 'important'
                      ? 'bg-amber-500 text-white shadow-sm'
                      : 'bg-slate-700 text-white shadow-sm'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-400'
                }`}
              >
                {p === 'urgent' ? 'জরুরি (+120h)' : p === 'important' ? 'গুরুত্বপূর্ণ (+48h)' : 'সাধারণ'}
              </button>
            ))}
          </div>

          <div className="h-4 w-px bg-slate-200 dark:bg-slate-800" />

          {/* Category dropdown */}
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-semibold text-slate-700 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
          >
            <option value="general">সাধারণ</option>
            <option value="intel">ইন্টেলিজেন্স</option>
            <option value="meeting">মিটিং</option>
            <option value="money">অর্থ লেনদেন</option>
            <option value="conflict">দ্বন্দ্ব / বিরোধ</option>
          </select>
        </div>

        {/* Money amount / direction (if money category or amount entered) */}
        {(category === 'money' || amount) && (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 rounded-xl bg-emerald-50/60 p-2.5 dark:bg-emerald-950/20 border border-emerald-200 dark:border-emerald-900/40">
            <div className="flex items-center gap-1.5">
              <DollarSign className="h-3.5 w-3.5 text-emerald-600" />
              <input
                type="number"
                min={0}
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="টাকার পরিমাণ (৳)"
                className="block w-full rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900 dark:text-white"
              />
            </div>

            <select
              value={direction}
              onChange={(e) => setDirection(e.target.value as any)}
              className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900 dark:text-white"
            >
              <option value="given">দিয়েছি (প্রাপ্য)</option>
              <option value="received">পেয়েছি (দেয়)</option>
            </select>
          </div>
        )}

        {/* Footer row: Due date & Submit */}
        <div className="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-slate-800/80">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Calendar className="h-3.5 w-3.5 text-slate-400" />
            <input
              type="date"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
              className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-400"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50 transition"
          >
            {isSubmitting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Send className="h-3.5 w-3.5" />
            )}
            <span>{t('feed.post_button')}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
