import React, { useState, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import {
  FileSpreadsheet,
  X,
  Upload,
  AlertTriangle,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ArrowRight,
  Check,
} from 'lucide-react';
import {
  apiFetch,
  type Schemas,
} from '../../api/client';

type BulkImportPreviewResponse = Schemas['BulkImportPreviewResponse'];
type BulkImportCommitResponse = Schemas['BulkImportCommitResponse'];

interface BulkImportWizardProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function BulkImportWizard({
  isOpen,
  onClose,
  onSuccess,
}: BulkImportWizardProps): React.ReactElement | null {
  const { t } = useTranslation();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [step, setStep] = useState<'upload' | 'preview' | 'complete'>('upload');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isPreviewing, setIsPreviewing] = useState(false);
  const [isCommitting, setIsCommitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [previewData, setPreviewData] = useState<BulkImportPreviewResponse | null>(null);
  const [selectedRowIndices, setSelectedRowIndices] = useState<Set<number>>(new Set());
  const [commitResult, setCommitResult] = useState<BulkImportCommitResponse | null>(null);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.name.endsWith('.csv') && file.type !== 'text/csv') {
      setError('দয়া করে একটি .csv ফাইল নির্বাচন করুন');
      return;
    }

    setError(null);
    setSelectedFile(file);
  };

  const handlePreview = async () => {
    if (!selectedFile) return;

    setError(null);
    setIsPreviewing(true);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const res = await apiFetch<BulkImportPreviewResponse>(
        '/api/v1/persons/bulk-import/preview',
        {
          method: 'POST',
          body: formData,
        }
      );
      setPreviewData(res);

      // Default select all valid rows
      const validSet = new Set<number>();
      res.rows.forEach((r) => {
        if (r.is_valid) validSet.add(r.row_index);
      });
      setSelectedRowIndices(validSet);
      setStep('preview');
    } catch (err: any) {
      setError(err.message || 'CSV প্রিভিউ ব্যর্থ হয়েছে');
    } finally {
      setIsPreviewing(false);
    }
  };

  const toggleRowSelect = (index: number) => {
    setSelectedRowIndices((prev) => {
      const next = new Set(prev);
      if (next.has(index)) {
        next.delete(index);
      } else {
        next.add(index);
      }
      return next;
    });
  };

  const toggleSelectAll = () => {
    if (!previewData) return;
    if (selectedRowIndices.size === previewData.valid_count) {
      setSelectedRowIndices(new Set());
    } else {
      const allValid = new Set<number>();
      previewData.rows.forEach((r) => {
        if (r.is_valid) allValid.add(r.row_index);
      });
      setSelectedRowIndices(allValid);
    }
  };

  const handleCommit = async () => {
    if (!previewData) return;

    setError(null);
    setIsCommitting(true);

    const items = previewData.rows.map((row) => ({
      row_index: row.row_index,
      action: selectedRowIndices.has(row.row_index) ? 'create' : 'skip',
      parsed_data: (row.parsed_data || {}) as Record<string, unknown>,
    }));

    try {
      const res = await apiFetch<BulkImportCommitResponse>(
        '/api/v1/persons/bulk-import/commit',
        {
          method: 'POST',
          body: JSON.stringify({ items }),
        }
      );
      setCommitResult(res);
      setStep('complete');
      onSuccess();
    } catch (err: any) {
      setError(err.message || 'ইম্পোর্ট সম্পন্ন করতে ব্যর্থ হয়েছে');
    } finally {
      setIsCommitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-4xl max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-400">
              <FileSpreadsheet className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {t('persons.bulk_import')}
              </h3>
              <p className="text-xs text-slate-500">
                একসাথে একাধিক ব্যক্তির তথ্য CSV ফাইল থেকে যুক্ত করুন
              </p>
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

        {/* Step 1: Upload */}
        {step === 'upload' && (
          <div className="mt-6 space-y-6">
            <div
              onClick={() => fileInputRef.current?.click()}
              className="flex flex-col items-center justify-center rounded-3xl border-2 border-dashed border-slate-300 bg-slate-50 p-10 cursor-pointer hover:border-emerald-500 hover:bg-emerald-50/20 dark:border-slate-700 dark:bg-slate-900 dark:hover:border-emerald-600 transition"
            >
              <Upload className="h-10 w-10 text-slate-400" />
              <p className="mt-3 text-sm font-semibold text-slate-700 dark:text-slate-300">
                {selectedFile ? selectedFile.name : 'CSV ফাইল এখানে ড্রপ করুন অথবা বাছাই করুন'}
              </p>
              <p className="mt-1 text-xs text-slate-400">
                কলাম: full_name, phones, division, district, upazila, occupation, para_village
              </p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                onChange={handleFileChange}
                className="hidden"
              />
            </div>

            <div className="rounded-2xl bg-slate-50 p-4 text-xs text-slate-600 dark:bg-slate-900 dark:text-slate-400">
              <div className="font-semibold text-slate-800 dark:text-slate-200 mb-1">
                CSV ফরম্যাটের উদাহরণ:
              </div>
              <pre className="font-mono text-[11px] overflow-x-auto text-slate-700 dark:text-slate-300">
                full_name,phones,division,district,upazila,occupation{'\n'}
                আলী হোসেন,01711223344,ঢাকা,ঢাকা,সাভার,ব্যবসায়ী{'\n'}
                করিম মিয়া,+8801811223344,খুলনা,কুষ্টিয়া,মিরপুর,শিক্ষক
              </pre>
            </div>

            <div className="flex justify-end gap-3 pt-4 border-t border-slate-100 dark:border-slate-800">
              <button
                type="button"
                onClick={onClose}
                className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
              >
                {t('common.cancel')}
              </button>
              <button
                type="button"
                onClick={handlePreview}
                disabled={!selectedFile || isPreviewing}
                className="flex items-center gap-1.5 rounded-xl bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-emerald-500/20 hover:bg-emerald-700 disabled:opacity-50 transition"
              >
                {isPreviewing ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span>প্রিভিউ যাচাই হচ্ছে...</span>
                  </>
                ) : (
                  <>
                    <span>পরের ধাপ (প্রিভিউ)</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Step 2: Preview Table */}
        {step === 'preview' && previewData && (
          <div className="mt-6 space-y-4">
            {/* Summary statistics */}
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-3 text-center dark:border-slate-800 dark:bg-slate-900">
                <div className="text-[10px] text-slate-400 font-semibold uppercase">মোট সারি</div>
                <div className="text-base font-bold text-slate-900 dark:text-white">
                  {previewData.total_rows}
                </div>
              </div>
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-3 text-center dark:border-emerald-900/40 dark:bg-emerald-950/20">
                <div className="text-[10px] text-emerald-700 font-semibold uppercase">সঠিক সারি</div>
                <div className="text-base font-bold text-emerald-800 dark:text-emerald-300">
                  {previewData.valid_count}
                </div>
              </div>
              <div className="rounded-2xl border border-red-200 bg-red-50/50 p-3 text-center dark:border-red-900/40 dark:bg-red-950/20">
                <div className="text-[10px] text-red-600 font-semibold uppercase">ভুল সারি</div>
                <div className="text-base font-bold text-red-700 dark:text-red-400">
                  {previewData.invalid_count}
                </div>
              </div>
            </div>

            {/* Interactive Rows Table */}
            <div className="max-h-96 overflow-y-auto rounded-2xl border border-slate-200 dark:border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-100 dark:bg-slate-900 text-slate-600 dark:text-slate-300">
                  <tr>
                    <th className="p-3 w-10">
                      <input
                        type="checkbox"
                        checked={selectedRowIndices.size === previewData.valid_count && previewData.valid_count > 0}
                        onChange={toggleSelectAll}
                        className="rounded"
                      />
                    </th>
                    <th className="p-3">#</th>
                    <th className="p-3">নাম</th>
                    <th className="p-3">ফোন</th>
                    <th className="p-3">এলাকা</th>
                    <th className="p-3">অবস্থা ও সতর্কতা</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                  {previewData.rows.map((row) => {
                    const isSelected = selectedRowIndices.has(row.row_index);
                    const raw = row.raw_data as any;
                    const parsed = (row.parsed_data || {}) as any;

                    return (
                      <tr
                        key={row.row_index}
                        className={`transition ${
                          !row.is_valid
                            ? 'bg-red-50/30 opacity-70'
                            : isSelected
                            ? 'bg-emerald-50/20'
                            : ''
                        }`}
                      >
                        <td className="p-3">
                          <input
                            type="checkbox"
                            disabled={!row.is_valid}
                            checked={isSelected}
                            onChange={() => toggleRowSelect(row.row_index)}
                            className="rounded"
                          />
                        </td>
                        <td className="p-3 font-mono text-[11px] text-slate-400">
                          {row.row_index + 1}
                        </td>
                        <td className="p-3 font-semibold text-slate-900 dark:text-white">
                          {parsed.full_name || raw.full_name || raw.name || '—'}
                        </td>
                        <td className="p-3 font-mono text-[11px] text-slate-500">
                          {parsed.phones?.join(', ') || raw.phones || raw.phone || '—'}
                        </td>
                        <td className="p-3 text-[11px] text-slate-500">
                          {parsed.upazila_id || raw.upazila || raw.district || '—'}
                        </td>
                        <td className="p-3 text-[11px]">
                          {row.is_valid ? (
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-semibold">
                                <CheckCircle2 className="h-3 w-3" />
                                <span>সঠিক</span>
                              </span>

                              {row.warnings && row.warnings.length > 0 && (
                                <span className="inline-flex items-center gap-0.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                                  <AlertTriangle className="h-2.5 w-2.5" />
                                  <span>{row.warnings.join(', ')}</span>
                                </span>
                              )}
                            </div>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-red-600 dark:text-red-400 font-semibold">
                              <AlertCircle className="h-3 w-3" />
                              <span>{row.errors?.join(', ') || 'ভুল তথ্য'}</span>
                            </span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Actions */}
            <div className="flex items-center justify-between pt-4 border-t border-slate-100 dark:border-slate-800">
              <button
                type="button"
                onClick={() => setStep('upload')}
                className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
              >
                ফিরে যান
              </button>

              <button
                type="button"
                onClick={handleCommit}
                disabled={selectedRowIndices.size === 0 || isCommitting}
                className="flex items-center gap-1.5 rounded-xl bg-emerald-600 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-emerald-500/20 hover:bg-emerald-700 disabled:opacity-50 transition"
              >
                {isCommitting ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    <span>ইম্পোর্ট হচ্ছে...</span>
                  </>
                ) : (
                  <>
                    <Check className="h-3.5 w-3.5" />
                    <span>{selectedRowIndices.size} টি এন্ট্রি নিশ্চিত করুন (Commit)</span>
                  </>
                )}
              </button>
            </div>
          </div>
        )}

        {/* Step 3: Complete Report */}
        {step === 'complete' && commitResult && (
          <div className="mt-6 space-y-6 text-center py-6">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-400">
              <Check className="h-8 w-8" />
            </div>

            <div>
              <h4 className="text-lg font-bold text-slate-900 dark:text-white">
                বাল্ক ইম্পোর্ট সফলভাবে সম্পন্ন হয়েছে!
              </h4>
              <p className="mt-1 text-xs text-slate-500">
                নতুন যুক্ত ব্যক্তি: <strong className="text-emerald-600">{commitResult.created_count}</strong> জন • বাদ দেওয়া হয়েছে: <strong>{commitResult.skipped_count}</strong> জন
              </p>
            </div>

            <div>
              <button
                type="button"
                onClick={onClose}
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-6 py-2.5 text-xs font-semibold text-white shadow-md shadow-blue-500/20 hover:bg-blue-700 transition"
              >
                <span>সম্পন্ন</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
