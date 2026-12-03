import React, { useState, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { X, Camera, Loader2, Upload, AlertCircle } from 'lucide-react';
import { apiFetch } from '../../api/client';

interface PhotoUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  personId: string;
  personName: string;
  currentPhotoUrl?: string | null;
}

export function PhotoUploadModal({
  isOpen,
  onClose,
  onSuccess,
  personId,
  personName,
  currentPhotoUrl,
}: PhotoUploadModalProps): React.ReactElement | null {
  const { t } = useTranslation();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      setError('দয়া করে একটি ছবি ফাইল নির্বাচন করুন (JPEG, PNG, WebP)');
      return;
    }

    if (file.size > 5 * 1024 * 1024) {
      setError('ফাইলের আকার সর্বোচ্চ ৫ মেগাবাইট (5MB)');
      return;
    }

    setError(null);
    setSelectedFile(file);
    const objectUrl = URL.createObjectURL(file);
    setPreviewUrl(objectUrl);
  };

  const handleUpload = async () => {
    if (!selectedFile) return;

    setError(null);
    setIsUploading(true);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      await apiFetch(`/api/v1/persons/${personId}/photo`, {
        method: 'POST',
        body: formData,
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.message || 'ছবি আপলোড করতে ব্যর্থ হয়েছে');
    } finally {
      setIsUploading(false);
    }
  };

  const handleClose = () => {
    if (previewUrl && previewUrl.startsWith('blob:')) {
      URL.revokeObjectURL(previewUrl);
    }
    setSelectedFile(null);
    setPreviewUrl(null);
    setError(null);
    onClose();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start sm:items-center justify-center bg-black/50 p-2 sm:p-4 backdrop-blur-sm overflow-y-auto">
      <div className="relative my-2 sm:my-8 w-full max-w-md max-h-[calc(100dvh-1rem)] sm:max-h-[90dvh] overflow-y-auto rounded-2xl sm:rounded-3xl border border-slate-200 bg-white p-4 sm:p-8 shadow-2xl dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-blue-100 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <Camera className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {t('persons.upload_photo')}
              </h3>
              <p className="text-xs text-slate-500">{personName}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleClose}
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

        <div className="mt-6 flex flex-col items-center gap-4">
          {/* Client-side Live Preview */}
          <div className="relative flex h-40 w-40 items-center justify-center overflow-hidden rounded-3xl border-4 border-slate-200 bg-slate-50 shadow-inner dark:border-slate-800 dark:bg-slate-900">
            {previewUrl ? (
              <img
                src={previewUrl}
                alt="Preview"
                className="h-full w-full object-cover"
              />
            ) : currentPhotoUrl ? (
              <img
                src={currentPhotoUrl}
                alt="Current"
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex flex-col items-center gap-1 text-slate-400">
                <Camera className="h-10 w-10" />
                <span className="text-[11px]">ছবি নির্বাচন করুন</span>
              </div>
            )}
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            onChange={handleFileChange}
            className="hidden"
          />

          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 transition"
          >
            <Upload className="h-3.5 w-3.5" />
            <span>{selectedFile ? 'অন্য ছবি বাছাই করুন' : 'ফাইল বাছাই করুন (JPEG, PNG, WebP)'}</span>
          </button>
        </div>

        <div className="flex items-center justify-end gap-3 pt-6 mt-6 border-t border-slate-100 dark:border-slate-800">
          <button
            type="button"
            onClick={handleClose}
            disabled={isUploading}
            className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800 transition"
          >
            {t('common.cancel')}
          </button>
          <button
            type="button"
            onClick={handleUpload}
            disabled={!selectedFile || isUploading}
            className="flex items-center gap-1.5 rounded-xl bg-blue-600 px-5 py-2 text-xs font-semibold text-white shadow-md shadow-blue-500/20 hover:bg-blue-700 disabled:opacity-50 transition"
          >
            {isUploading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>আপলোড হচ্ছে...</span>
              </>
            ) : (
              <span>সংরক্ষণ করুন</span>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
