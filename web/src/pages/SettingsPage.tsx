import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import QRCode from 'qrcode';
import {
  KeyRound,
  ShieldCheck,
  ShieldAlert,
  Moon,
  Sun,
  Languages,
  Server,
  CheckCircle2,
  AlertCircle,
  Copy,
  Check,
  Lock,
  RefreshCw,
  UserCheck,
  Database,
  Download,
  Upload,
  AlertTriangle,
  FileArchive,
  Sparkles,
  Search,
} from 'lucide-react';
import {
  apiFetch,
  backupApi,
  type BackupRestoreResponse,
  type PersonResponse,
  type UserResponse,
} from '../api/client';
import { useAuthStore } from '../stores/authStore';
import { useThemeStore } from '../stores/themeStore';

interface HealthResponse {
  status: string;
  db: string;
  version: string;
}

interface TotpSetupData {
  secret: string;
  otpauth_url: string;
}

export function SettingsPage(): React.ReactElement {
  const { t, i18n } = useTranslation();
  const { user, setUser } = useAuthStore();
  const { theme, setTheme } = useThemeStore();
  const queryClient = useQueryClient();

  // Owner Self (Ego) Node state
  const [egoSearchQuery, setEgoSearchQuery] = useState('');
  const [egoCandidates, setEgoCandidates] = useState<PersonResponse[]>([]);
  const [selectedEgoCandidate, setSelectedEgoCandidate] = useState<PersonResponse | null>(null);
  const [egoLoading, setEgoLoading] = useState(false);
  const [egoError, setEgoError] = useState<string | null>(null);
  const [egoSuccess, setEgoSuccess] = useState<string | null>(null);

  const { data: currentEgoData, refetch: refetchEgo } = useQuery<{ items: PersonResponse[] }>({
    queryKey: ['ego-person'],
    queryFn: () => apiFetch<{ items: PersonResponse[] }>('/api/v1/persons?is_self=true&limit=1'),
    staleTime: 30000,
  });

  const currentEgo = currentEgoData?.items?.[0] || null;

  useEffect(() => {
    if (!egoSearchQuery.trim() || selectedEgoCandidate) {
      setEgoCandidates([]);
      return;
    }
    let active = true;
    const timer = setTimeout(() => {
      apiFetch<{ items: PersonResponse[] }>(
        `/api/v1/persons?q=${encodeURIComponent(egoSearchQuery.trim())}&limit=8`
      )
        .then((res) => {
          if (active) setEgoCandidates(res.items || []);
        })
        .catch(() => {
          if (active) setEgoCandidates([]);
        });
    }, 250);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [egoSearchQuery, selectedEgoCandidate]);

  const handleChangeEgo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedEgoCandidate) return;

    setEgoLoading(true);
    setEgoError(null);
    setEgoSuccess(null);

    try {
      await apiFetch(`/api/v1/persons/${selectedEgoCandidate.id}/set-self`, {
        method: 'POST',
      });
      setEgoSuccess(t('settings.ego_success'));
      setSelectedEgoCandidate(null);
      setEgoSearchQuery('');
      await refetchEgo();
      queryClient.invalidateQueries({ queryKey: ['persons'] });
      queryClient.invalidateQueries({ queryKey: ['graph'] });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : t('common.error');
      setEgoError(msg);
    } finally {
      setEgoLoading(false);
    }
  };

  // Password state
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [passwordLoading, setPasswordLoading] = useState(false);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);

  // 2FA state
  const [totpSetupData, setTotpSetupData] = useState<TotpSetupData | null>(null);
  const [qrCodeUrl, setQrCodeUrl] = useState<string | null>(null);
  const [copiedSecret, setCopiedSecret] = useState(false);
  const [verificationCode, setVerificationCode] = useState('');
  const [totpLoading, setTotpLoading] = useState(false);
  const [totpError, setTotpError] = useState<string | null>(null);
  const [totpSuccess, setTotpSuccess] = useState<string | null>(null);

  // 2FA disable state
  const [showDisableModal, setShowDisableModal] = useState(false);
  const [disablePassword, setDisablePassword] = useState('');
  const [disableLoading, setDisableLoading] = useState(false);
  const [disableError, setDisableError] = useState<string | null>(null);

  // Backup & Restore state
  const [backupTab, setBackupTab] = useState<'export' | 'restore'>('export');

  // Export state
  const [exportPassword, setExportPassword] = useState('');
  const [exportPasswordConfirm, setExportPasswordConfirm] = useState('');
  const [exportLoading, setExportLoading] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [exportSuccess, setExportSuccess] = useState<string | null>(null);

  // Restore state
  const [restoreFile, setRestoreFile] = useState<File | null>(null);
  const [restorePassword, setRestorePassword] = useState('');
  const [restoreOwnerPassword, setRestoreOwnerPassword] = useState('');
  const [restoreMode, setRestoreMode] = useState<'merge' | 'replace'>('merge');
  const [showReplaceModal, setShowReplaceModal] = useState(false);
  const [restoreLoading, setRestoreLoading] = useState(false);
  const [restoreError, setRestoreError] = useState<string | null>(null);
  const [restoreResult, setRestoreResult] = useState<BackupRestoreResponse | null>(null);

  const handleExportBackup = async (e: React.FormEvent) => {
    e.preventDefault();
    setExportError(null);
    setExportSuccess(null);

    if (exportPassword.length < 12) {
      setExportError(t('settings.backup_password_min_length'));
      return;
    }

    if (exportPassword !== exportPasswordConfirm) {
      setExportError(t('settings.password_mismatch'));
      return;
    }

    setExportLoading(true);
    try {
      const blob = await backupApi.exportBackup(exportPassword);
      const url = window.URL.createObjectURL(blob);
      const now = new Date();
      const pad = (n: number) => n.toString().padStart(2, '0');
      const ts = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}`;
      const filename = `personal-graph-${ts}.pgb`;

      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      window.URL.revokeObjectURL(url);

      setExportSuccess(t('settings.export_success'));
      setExportPassword('');
      setExportPasswordConfirm('');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : t('common.error');
      setExportError(msg);
    } finally {
      setExportLoading(false);
    }
  };

  const executeRestore = async () => {
    if (!restoreFile) {
      setRestoreError(t('settings.select_backup_file'));
      return;
    }
    if (!restorePassword) {
      setRestoreError(t('settings.backup_decrypt_password'));
      return;
    }
    if (!restoreOwnerPassword) {
      setRestoreError(t('settings.owner_confirm_password'));
      return;
    }

    setRestoreLoading(true);
    setRestoreError(null);
    setRestoreResult(null);

    try {
      const formData = new FormData();
      formData.append('file', restoreFile);
      formData.append('password', restorePassword);
      formData.append('owner_password', restoreOwnerPassword);
      formData.append('mode', restoreMode);

      const res = await backupApi.restoreBackup(formData);
      setRestoreResult(res);
      setRestorePassword('');
      setRestoreOwnerPassword('');
      setShowReplaceModal(false);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : t('common.error');
      setRestoreError(msg);
    } finally {
      setRestoreLoading(false);
    }
  };

  const handleRestoreSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setRestoreError(null);

    if (!restoreFile) {
      setRestoreError(t('settings.select_backup_file'));
      return;
    }
    if (restorePassword.length < 1) {
      setRestoreError(t('settings.backup_decrypt_password'));
      return;
    }
    if (restoreOwnerPassword.length < 1) {
      setRestoreError(t('settings.owner_confirm_password'));
      return;
    }

    if (restoreMode === 'replace') {
      setShowReplaceModal(true);
      return;
    }

    executeRestore();
  };

  // Health status query
  const {
    data: health,
    isLoading: healthLoading,
    refetch: refetchHealth,
    isRefetching: healthRefetching,
  } = useQuery<HealthResponse>({
    queryKey: ['system-health'],
    queryFn: () => apiFetch<HealthResponse>('/api/v1/health'),
    staleTime: 30000,
  });

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setPasswordError(null);
    setPasswordSuccess(null);

    if (newPassword.length < 12) {
      setPasswordError(t('settings.password_min_length'));
      return;
    }

    if (newPassword !== confirmPassword) {
      setPasswordError(t('settings.password_mismatch'));
      return;
    }

    setPasswordLoading(true);
    try {
      await apiFetch('/api/v1/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          old_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setPasswordSuccess(t('settings.password_success'));
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (err) {
      setPasswordError(err instanceof Error ? err.message : t('common.error'));
    } finally {
      setPasswordLoading(false);
    }
  };

  const handleStart2FASetup = async () => {
    setTotpLoading(true);
    setTotpError(null);
    setTotpSuccess(null);
    try {
      const data = await apiFetch<TotpSetupData>('/api/v1/auth/2fa/setup', {
        method: 'POST',
      });
      setTotpSetupData(data);
      const url = await QRCode.toDataURL(data.otpauth_url, {
        width: 220,
        margin: 2,
        color: {
          dark: '#0f172a',
          light: '#ffffff',
        },
      });
      setQrCodeUrl(url);
    } catch (err) {
      setTotpError(err instanceof Error ? err.message : t('common.error'));
    } finally {
      setTotpLoading(false);
    }
  };

  const handleVerify2FA = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!verificationCode || verificationCode.trim().length !== 6) {
      setTotpError('Please enter a 6-digit code');
      return;
    }

    setTotpLoading(true);
    setTotpError(null);
    try {
      await apiFetch('/api/v1/auth/2fa/enable', {
        method: 'POST',
        body: JSON.stringify({ code: verificationCode.trim() }),
      });
      const me = await apiFetch<UserResponse>('/api/v1/auth/me');
      setUser(me);
      setTotpSuccess(t('settings.totp_success_enabled'));
      setTotpSetupData(null);
      setQrCodeUrl(null);
      setVerificationCode('');
    } catch (err) {
      setTotpError(err instanceof Error ? err.message : t('common.error'));
    } finally {
      setTotpLoading(false);
    }
  };

  const handleDisable2FA = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!disablePassword) {
      setDisableError('Password is required');
      return;
    }

    setDisableLoading(true);
    setDisableError(null);
    try {
      await apiFetch('/api/v1/auth/2fa/disable', {
        method: 'POST',
        body: JSON.stringify({ password: disablePassword }),
      });
      const me = await apiFetch<UserResponse>('/api/v1/auth/me');
      setUser(me);
      setTotpSuccess(t('settings.totp_success_disabled'));
      setShowDisableModal(false);
      setDisablePassword('');
    } catch (err) {
      setDisableError(err instanceof Error ? err.message : t('common.error'));
    } finally {
      setDisableLoading(false);
    }
  };

  const copySecret = () => {
    if (!totpSetupData?.secret) return;
    navigator.clipboard.writeText(totpSetupData.secret);
    setCopiedSecret(true);
    setTimeout(() => setCopiedSecret(false), 2000);
  };

  return (
    <div className="space-y-6 max-w-4xl pb-16">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          {t('settings.title')}
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          {t('settings.account')} & {t('settings.preferences')}
        </p>
      </div>

      {/* Account Info Card */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm">
        <div className="flex items-center gap-3 mb-4">
          <div className="p-2 bg-indigo-50 dark:bg-indigo-950/60 rounded-lg text-indigo-600 dark:text-indigo-400">
            <UserCheck className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {t('settings.account')}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Personal Graph Owner Account
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-slate-100 dark:border-slate-700/60">
          <div>
            <span className="text-xs font-medium text-slate-400 dark:text-slate-500 uppercase">
              {t('auth.username')}
            </span>
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 mt-0.5">
              {user?.username || '—'}
            </p>
          </div>
          <div>
            <span className="text-xs font-medium text-slate-400 dark:text-slate-500 uppercase">
              2FA Status
            </span>
            <div className="flex items-center gap-1.5 mt-0.5">
              {user?.totp_enabled ? (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-emerald-100 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-400">
                  <ShieldCheck className="w-3.5 h-3.5" />
                  Enabled
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-300">
                  <ShieldAlert className="w-3.5 h-3.5" />
                  Disabled
                </span>
              )}
            </div>
          </div>
          <div>
            <span className="text-xs font-medium text-slate-400 dark:text-slate-500 uppercase">
              Role
            </span>
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-200 mt-0.5">
              Single-Owner (Full Access)
            </p>
          </div>
        </div>
      </div>

      {/* Owner Self (Ego) Node Selection */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm">
        <div className="flex items-center gap-3 mb-4">
          <div className="p-2 bg-amber-50 dark:bg-amber-950/60 rounded-lg text-amber-600 dark:text-amber-400">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {t('settings.ego_title')}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('settings.ego_desc')}
            </p>
          </div>
        </div>

        <div className="mb-4 p-3 rounded-lg bg-slate-50 dark:bg-slate-900/50 border border-slate-200 dark:border-slate-700/70 flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400 block">
              {t('settings.ego_current')}
            </span>
            {currentEgo ? (
              <div className="flex items-center gap-2 mt-0.5">
                <Link
                  to={`/persons/${currentEgo.id}`}
                  className="text-sm font-bold text-indigo-600 dark:text-indigo-400 hover:underline"
                >
                  {currentEgo.full_name}
                </Link>
                {currentEgo.occupation && (
                  <span className="text-xs text-slate-500 dark:text-slate-400">
                    ({currentEgo.occupation})
                  </span>
                )}
              </div>
            ) : (
              <span className="text-sm text-slate-500 dark:text-slate-400 mt-0.5 block">
                {t('settings.ego_none')}
              </span>
            )}
          </div>
        </div>

        {egoSuccess && (
          <div className="mb-4 p-3 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-lg flex items-center gap-2 text-sm text-emerald-800 dark:text-emerald-300">
            <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
            <span>{egoSuccess}</span>
          </div>
        )}

        {egoError && (
          <div className="mb-4 p-3 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-lg flex items-center gap-2 text-sm text-red-800 dark:text-red-300">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>{egoError}</span>
          </div>
        )}

        <form onSubmit={handleChangeEgo} className="space-y-3 max-w-lg">
          <div className="relative">
            {selectedEgoCandidate ? (
              <div className="flex items-center justify-between rounded-lg border border-amber-300 bg-amber-50/70 dark:border-amber-700 dark:bg-amber-950/30 px-3 py-2">
                <div>
                  <span className="text-sm font-semibold text-slate-900 dark:text-white">
                    {selectedEgoCandidate.full_name}
                  </span>
                  {selectedEgoCandidate.occupation && (
                    <span className="ml-2 text-xs text-slate-500">
                      ({selectedEgoCandidate.occupation})
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedEgoCandidate(null);
                    setEgoSearchQuery('');
                  }}
                  className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                >
                  {t('common.edit')}
                </button>
              </div>
            ) : (
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={egoSearchQuery}
                  onChange={(e) => setEgoSearchQuery(e.target.value)}
                  placeholder={t('settings.ego_search_placeholder')}
                  className="w-full pl-9 pr-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-amber-500 text-sm"
                />
                {egoCandidates.length > 0 && (
                  <div className="absolute left-0 right-0 top-full z-20 mt-1 max-h-48 overflow-y-auto rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-1 shadow-xl">
                    {egoCandidates.map((p) => (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => {
                          setSelectedEgoCandidate(p);
                          setEgoCandidates([]);
                        }}
                        className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-xs hover:bg-amber-50 dark:hover:bg-amber-950/50"
                      >
                        <span className="font-semibold text-slate-900 dark:text-white">
                          {p.full_name}
                        </span>
                        {p.occupation && (
                          <span className="text-[11px] text-slate-400">{p.occupation}</span>
                        )}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={!selectedEgoCandidate || egoLoading}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-amber-600 hover:bg-amber-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
          >
            <Sparkles className="w-4 h-4" />
            <span>{egoLoading ? t('common.loading') : t('settings.ego_save_btn')}</span>
          </button>
        </form>
      </div>

      {/* Preferences (Theme & Language) */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900 dark:text-white mb-4">
          {t('settings.preferences')}
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          {/* Language Selector */}
          <div>
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
              <Languages className="w-4 h-4 text-slate-500" />
              {t('settings.language')}
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => i18n.changeLanguage('bn')}
                className={`px-3 py-2 text-sm font-medium rounded-lg border transition-all ${
                  i18n.language.startsWith('bn')
                    ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:border-indigo-500 dark:text-indigo-300'
                    : 'border-slate-300 dark:border-slate-600 hover:bg-slate-50 dark:hover:bg-slate-700/50 text-slate-700 dark:text-slate-300'
                }`}
              >
                বাংলা (Bengali)
              </button>
              <button
                type="button"
                onClick={() => i18n.changeLanguage('en')}
                className={`px-3 py-2 text-sm font-medium rounded-lg border transition-all ${
                  i18n.language.startsWith('en')
                    ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:border-indigo-500 dark:text-indigo-300'
                    : 'border-slate-300 dark:border-slate-600 hover:bg-slate-50 dark:hover:bg-slate-700/50 text-slate-700 dark:text-slate-300'
                }`}
              >
                English
              </button>
            </div>
          </div>

          {/* Theme Selector */}
          <div>
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
              {theme === 'dark' ? <Moon className="w-4 h-4 text-slate-500" /> : <Sun className="w-4 h-4 text-slate-500" />}
              {t('settings.theme')}
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setTheme('light')}
                className={`flex items-center justify-center gap-2 px-3 py-2 text-sm font-medium rounded-lg border transition-all ${
                  theme === 'light'
                    ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:border-indigo-500 dark:text-indigo-300'
                    : 'border-slate-300 dark:border-slate-600 hover:bg-slate-50 dark:hover:bg-slate-700/50 text-slate-700 dark:text-slate-300'
                }`}
              >
                <Sun className="w-4 h-4" />
                {t('settings.light')}
              </button>
              <button
                type="button"
                onClick={() => setTheme('dark')}
                className={`flex items-center justify-center gap-2 px-3 py-2 text-sm font-medium rounded-lg border transition-all ${
                  theme === 'dark'
                    ? 'border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:border-indigo-500 dark:text-indigo-300'
                    : 'border-slate-300 dark:border-slate-600 hover:bg-slate-50 dark:hover:bg-slate-700/50 text-slate-700 dark:text-slate-300'
                }`}
              >
                <Moon className="w-4 h-4" />
                {t('settings.dark')}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Two-Factor Authentication (2FA) */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className={`p-2 rounded-lg ${user?.totp_enabled ? 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400' : 'bg-amber-50 dark:bg-amber-950/60 text-amber-600 dark:text-amber-400'}`}>
              {user?.totp_enabled ? <ShieldCheck className="w-5 h-5" /> : <ShieldAlert className="w-5 h-5" />}
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                {t('settings.setup_2fa')}
              </h2>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
                {user?.totp_enabled
                  ? t('settings.totp_enabled_status')
                  : t('settings.totp_disabled_status')}
              </p>
            </div>
          </div>

          <div>
            {user?.totp_enabled ? (
              <button
                type="button"
                onClick={() => {
                  setShowDisableModal(true);
                  setDisableError(null);
                }}
                className="px-3.5 py-1.5 text-sm font-medium text-red-600 hover:text-red-700 dark:text-red-400 border border-red-200 dark:border-red-900/50 hover:bg-red-50 dark:hover:bg-red-950/30 rounded-lg transition-colors"
              >
                {t('settings.disable_2fa')}
              </button>
            ) : !totpSetupData ? (
              <button
                type="button"
                onClick={handleStart2FASetup}
                disabled={totpLoading}
                className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
              >
                {totpLoading ? t('common.loading') : t('settings.enable_2fa')}
              </button>
            ) : null}
          </div>
        </div>

        {/* Success Alert */}
        {totpSuccess && (
          <div className="mt-4 p-3 bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 rounded-lg text-sm text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{totpSuccess}</span>
          </div>
        )}

        {/* Error Alert */}
        {totpError && (
          <div className="mt-4 p-3 bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 rounded-lg text-sm text-red-700 dark:text-red-300 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{totpError}</span>
          </div>
        )}

        {/* Setup Flow when initiated */}
        {totpSetupData && !user?.totp_enabled && (
          <div className="mt-6 p-4 sm:p-6 bg-slate-50 dark:bg-slate-900/60 rounded-xl border border-slate-200 dark:border-slate-700/80 space-y-4">
            <div className="text-sm text-slate-700 dark:text-slate-300">
              <span className="font-semibold text-slate-900 dark:text-white">Step 1: </span>
              {t('settings.totp_scan_instructions')}
            </div>

            <div className="flex flex-col sm:flex-row items-center gap-6">
              {qrCodeUrl && (
                <div className="p-3 bg-white rounded-lg border border-slate-200 dark:border-slate-700 shadow-sm shrink-0">
                  <img src={qrCodeUrl} alt="2FA QR Code" className="w-44 h-44 rounded" />
                </div>
              )}

              <div className="space-y-3 w-full">
                <div>
                  <label className="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1">
                    {t('settings.secret_key')}
                  </label>
                  <div className="flex items-center gap-2">
                    <code className="px-3 py-1.5 bg-slate-200 dark:bg-slate-800 text-indigo-700 dark:text-indigo-300 rounded font-mono text-sm tracking-wider select-all">
                      {totpSetupData.secret}
                    </code>
                    <button
                      type="button"
                      onClick={copySecret}
                      className="p-1.5 text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white rounded border border-slate-300 dark:border-slate-600 hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
                      title="Copy Key"
                    >
                      {copiedSecret ? <Check className="w-4 h-4 text-emerald-600" /> : <Copy className="w-4 h-4" />}
                    </button>
                  </div>
                </div>

                <form onSubmit={handleVerify2FA} className="space-y-3 pt-2">
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      <span className="text-slate-900 dark:text-white">Step 2: </span>
                      {t('settings.totp_enter_code')}
                    </label>
                    <input
                      type="text"
                      inputMode="numeric"
                      pattern="[0-9]*"
                      maxLength={6}
                      autoFocus
                      placeholder="123456"
                      value={verificationCode}
                      onChange={(e) => setVerificationCode(e.target.value.replace(/\D/g, ''))}
                      className="w-40 px-3 py-2 text-center tracking-widest font-mono text-lg font-bold rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>

                  <div className="flex items-center gap-3">
                    <button
                      type="submit"
                      disabled={totpLoading || verificationCode.length !== 6}
                      className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
                    >
                      {totpLoading ? t('common.loading') : t('settings.totp_verify_button')}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setTotpSetupData(null);
                        setQrCodeUrl(null);
                        setVerificationCode('');
                        setTotpError(null);
                      }}
                      className="px-3 py-2 text-sm text-slate-600 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white"
                    >
                      {t('common.cancel')}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Disable 2FA Modal Dialog */}
      {showDisableModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/50 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 max-w-md w-full shadow-xl">
            <h3 className="text-lg font-semibold text-slate-900 dark:text-white mb-2">
              {t('settings.disable_2fa')}
            </h3>
            <p className="text-sm text-slate-600 dark:text-slate-400 mb-4">
              {t('settings.totp_disable_prompt')}
            </p>

            {disableError && (
              <div className="mb-4 p-2.5 bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 rounded-lg text-sm text-red-700 dark:text-red-300 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{disableError}</span>
              </div>
            )}

            <form onSubmit={handleDisable2FA} className="space-y-4">
              <div>
                <input
                  type="password"
                  placeholder={t('auth.password')}
                  value={disablePassword}
                  onChange={(e) => setDisablePassword(e.target.value)}
                  autoFocus
                  required
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-red-500 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowDisableModal(false)}
                  className="px-3 py-1.5 text-sm text-slate-600 hover:text-slate-800 dark:text-slate-400 dark:hover:text-white"
                >
                  {t('common.cancel')}
                </button>
                <button
                  type="submit"
                  disabled={disableLoading || !disablePassword}
                  className="px-4 py-1.5 text-sm font-medium text-white bg-red-600 hover:bg-red-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
                >
                  {disableLoading ? t('common.loading') : t('common.confirm')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Change Password */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm">
        <div className="flex items-center gap-3 mb-4">
          <div className="p-2 bg-indigo-50 dark:bg-indigo-950/60 rounded-lg text-indigo-600 dark:text-indigo-400">
            <KeyRound className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {t('settings.change_password')}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Must be at least 12 characters
            </p>
          </div>
        </div>

        {passwordSuccess && (
          <div className="mb-4 p-3 bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 rounded-lg text-sm text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{passwordSuccess}</span>
          </div>
        )}

        {passwordError && (
          <div className="mb-4 p-3 bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 rounded-lg text-sm text-red-700 dark:text-red-300 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{passwordError}</span>
          </div>
        )}

        <form onSubmit={handlePasswordChange} className="space-y-4 max-w-md">
          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              {t('settings.current_password')}
            </label>
            <div className="relative">
              <input
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full px-3 py-2 pr-9 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
              />
              <Lock className="w-4 h-4 text-slate-400 absolute right-3 top-2.5" />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              {t('settings.new_password')}
            </label>
            <input
              type="password"
              required
              minLength={12}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
              {t('settings.confirm_password')}
            </label>
            <input
              type="password"
              required
              minLength={12}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={passwordLoading}
            className="px-4 py-2 text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
          >
            {passwordLoading ? t('common.loading') : t('settings.change_password')}
          </button>
        </form>
      </div>

      {/* Backup & Restore (§14.2) */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-2 bg-emerald-50 dark:bg-emerald-950/60 rounded-lg text-emerald-600 dark:text-emerald-400">
            <Database className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              {t('settings.backup_restore_title')}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('settings.backup_restore_desc')}
            </p>
          </div>
        </div>

        {/* Tab switch */}
        <div className="flex border-b border-slate-200 dark:border-slate-700 mb-6">
          <button
            type="button"
            onClick={() => setBackupTab('export')}
            className={`flex items-center gap-2 px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              backupTab === 'export'
                ? 'border-emerald-600 text-emerald-600 dark:text-emerald-400 dark:border-emerald-400'
                : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200'
            }`}
          >
            <Download className="w-4 h-4" />
            {t('settings.export_title')}
          </button>
          <button
            type="button"
            onClick={() => setBackupTab('restore')}
            className={`flex items-center gap-2 px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              backupTab === 'restore'
                ? 'border-emerald-600 text-emerald-600 dark:text-emerald-400 dark:border-emerald-400'
                : 'border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400 dark:hover:text-slate-200'
            }`}
          >
            <Upload className="w-4 h-4" />
            {t('settings.restore_title')}
          </button>
        </div>

        {/* Export Tab */}
        {backupTab === 'export' && (
          <div>
            <p className="text-sm text-slate-600 dark:text-slate-300 mb-4">
              {t('settings.export_desc')}
            </p>

            {exportSuccess && (
              <div className="mb-4 p-3 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-lg flex items-center gap-2 text-sm text-emerald-800 dark:text-emerald-300">
                <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
                <span>{exportSuccess}</span>
              </div>
            )}

            {exportError && (
              <div className="mb-4 p-3 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-lg flex items-center gap-2 text-sm text-red-800 dark:text-red-300">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{exportError}</span>
              </div>
            )}

            <form onSubmit={handleExportBackup} className="space-y-4 max-w-md">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  {t('settings.backup_password')}
                </label>
                <input
                  type="password"
                  data-testid="export-password-input"
                  placeholder="••••••••••••"
                  value={exportPassword}
                  onChange={(e) => setExportPassword(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm"
                  required
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  {t('settings.backup_password_confirm')}
                </label>
                <input
                  type="password"
                  data-testid="export-password-confirm-input"
                  placeholder="••••••••••••"
                  value={exportPasswordConfirm}
                  onChange={(e) => setExportPasswordConfirm(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm"
                  required
                />
              </div>

              <button
                type="submit"
                disabled={exportLoading}
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
              >
                <Download className="w-4 h-4" />
                {exportLoading ? t('settings.exporting') : t('settings.export_btn')}
              </button>
            </form>
          </div>
        )}

        {/* Restore Tab */}
        {backupTab === 'restore' && (
          <div>
            <p className="text-sm text-slate-600 dark:text-slate-300 mb-4">
              {t('settings.restore_desc')}
            </p>

            {restoreResult && (
              <div className="mb-6 p-4 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-lg space-y-2 text-sm text-emerald-800 dark:text-emerald-300">
                <div className="flex items-center gap-2 font-medium">
                  <CheckCircle2 className="w-5 h-5 flex-shrink-0" />
                  <span>{t('settings.restore_success')}</span>
                </div>
                <div className="text-xs space-y-1 pl-7">
                  <p>
                    <span className="font-semibold">{t('settings.restore_result_rows')}:</span>{' '}
                    {restoreResult.rows_restored}
                  </p>
                  <p>
                    <span className="font-semibold">{t('settings.restore_result_mode')}:</span>{' '}
                    {restoreResult.mode}
                  </p>
                  <div className="mt-2">
                    <span className="font-semibold">{t('settings.restore_table_breakdown')}</span>
                    <ul className="list-disc pl-4 mt-1 grid grid-cols-2 gap-x-4 gap-y-0.5">
                      {Object.entries(restoreResult.tables).map(([tbl, count]) => (
                        <li key={tbl}>
                          {tbl}: {count}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            )}

            {restoreError && (
              <div className="mb-4 p-3 bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 rounded-lg flex items-center gap-2 text-sm text-red-800 dark:text-red-300">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{restoreError}</span>
              </div>
            )}

            <form onSubmit={handleRestoreSubmit} className="space-y-4 max-w-lg">
              {/* File picker */}
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  {t('settings.select_backup_file')}
                </label>
                <div className="flex items-center gap-3">
                  <input
                    type="file"
                    accept=".pgb"
                    id="backup-file-input"
                    data-testid="backup-file-input"
                    onChange={(e) => setRestoreFile(e.target.files?.[0] || null)}
                    className="block w-full text-xs text-slate-500 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-medium file:bg-slate-100 dark:file:bg-slate-700 file:text-slate-700 dark:file:text-slate-200 hover:file:bg-slate-200 cursor-pointer"
                    required
                  />
                </div>
                {restoreFile && (
                  <p className="text-xs text-slate-500 mt-1 flex items-center gap-1">
                    <FileArchive className="w-3.5 h-3.5" />
                    {restoreFile.name} ({(restoreFile.size / 1024).toFixed(1)} KB)
                  </p>
                )}
              </div>

              {/* Decrypt password */}
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  {t('settings.backup_decrypt_password')}
                </label>
                <input
                  type="password"
                  data-testid="restore-decrypt-password-input"
                  placeholder="••••••••••••"
                  value={restorePassword}
                  onChange={(e) => setRestorePassword(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm"
                  required
                />
              </div>

              {/* Owner account password */}
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  {t('settings.owner_confirm_password')}
                </label>
                <input
                  type="password"
                  data-testid="restore-owner-password-input"
                  placeholder="••••••••••••"
                  value={restoreOwnerPassword}
                  onChange={(e) => setRestoreOwnerPassword(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 text-sm"
                  required
                />
              </div>

              {/* Mode Selection */}
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-2">
                  {t('settings.restore_mode')}
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <label
                    className={`flex flex-col p-3 rounded-lg border cursor-pointer transition-colors ${
                      restoreMode === 'merge'
                        ? 'border-emerald-500 bg-emerald-50/50 dark:bg-emerald-950/20'
                        : 'border-slate-200 dark:border-slate-700 hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <input
                        type="radio"
                        name="restoreMode"
                        value="merge"
                        checked={restoreMode === 'merge'}
                        onChange={() => setRestoreMode('merge')}
                        className="text-emerald-600 focus:ring-emerald-500"
                      />
                      <span className="text-xs font-semibold text-slate-900 dark:text-white">
                        {t('settings.mode_merge')}
                      </span>
                    </div>
                    <span className="text-2xs text-slate-500 dark:text-slate-400 mt-1 pl-5">
                      {t('settings.mode_merge_desc')}
                    </span>
                  </label>

                  <label
                    className={`flex flex-col p-3 rounded-lg border cursor-pointer transition-colors ${
                      restoreMode === 'replace'
                        ? 'border-red-500 bg-red-50/50 dark:bg-red-950/20'
                        : 'border-slate-200 dark:border-slate-700 hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <input
                        type="radio"
                        name="restoreMode"
                        value="replace"
                        checked={restoreMode === 'replace'}
                        onChange={() => setRestoreMode('replace')}
                        className="text-red-600 focus:ring-red-500"
                      />
                      <span className="text-xs font-semibold text-red-600 dark:text-red-400">
                        {t('settings.mode_replace')}
                      </span>
                    </div>
                    <span className="text-2xs text-slate-500 dark:text-slate-400 mt-1 pl-5">
                      {t('settings.mode_replace_desc')}
                    </span>
                  </label>
                </div>
              </div>

              <button
                type="submit"
                disabled={restoreLoading}
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-white bg-emerald-600 hover:bg-emerald-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
              >
                <Upload className="w-4 h-4" />
                {restoreLoading ? t('settings.restoring') : t('settings.restore_btn')}
              </button>
            </form>
          </div>
        )}

        {/* Replace Mode Safety Confirmation Modal */}
        {showReplaceModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm">
            <div className="bg-white dark:bg-slate-800 rounded-xl max-w-md w-full p-6 shadow-xl border border-red-200 dark:border-red-800">
              <div className="flex items-center gap-3 text-red-600 dark:text-red-400 mb-3">
                <AlertTriangle className="w-6 h-6 flex-shrink-0" />
                <h3 className="text-base font-bold text-slate-900 dark:text-white">
                  {t('settings.replace_warning_title')}
                </h3>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-300 mb-6 leading-relaxed">
                {t('settings.replace_warning_text')}
              </p>
              <div className="flex items-center justify-end gap-3">
                <button
                  type="button"
                  onClick={() => setShowReplaceModal(false)}
                  disabled={restoreLoading}
                  className="px-4 py-2 text-xs font-medium text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg border border-slate-200 dark:border-slate-700 transition-colors"
                >
                  {t('common.cancel')}
                </button>
                <button
                  type="button"
                  onClick={executeRestore}
                  disabled={restoreLoading}
                  className="px-4 py-2 text-xs font-semibold text-white bg-red-600 hover:bg-red-700 rounded-lg shadow-sm transition-colors disabled:opacity-50"
                >
                  {restoreLoading ? t('settings.restoring') : t('common.confirm')}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* System Status & Health */}
      <div className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-6 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-indigo-50 dark:bg-indigo-950/60 rounded-lg text-indigo-600 dark:text-indigo-400">
              <Server className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                {t('settings.about')}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {t('app.system_status')}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => refetchHealth()}
            disabled={healthRefetching || healthLoading}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg border border-slate-200 dark:border-slate-700 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${healthRefetching ? 'animate-spin text-indigo-600' : ''}`} />
            Refresh
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2 border-t border-slate-100 dark:border-slate-700/60">
          <div className="p-3 bg-slate-50 dark:bg-slate-900/40 rounded-lg border border-slate-100 dark:border-slate-800">
            <span className="text-xs text-slate-500 dark:text-slate-400">API Status</span>
            <div className="flex items-center gap-2 mt-1">
              <span
                className={`w-2 h-2 rounded-full ${
                  health?.status === 'ok' ? 'bg-emerald-500' : 'bg-red-500'
                }`}
              />
              <span className="text-sm font-semibold text-slate-900 dark:text-white">
                {healthLoading ? 'Checking...' : health?.status === 'ok' ? 'Healthy' : 'Degraded'}
              </span>
            </div>
          </div>

          <div className="p-3 bg-slate-50 dark:bg-slate-900/40 rounded-lg border border-slate-100 dark:border-slate-800">
            <span className="text-xs text-slate-500 dark:text-slate-400">{t('app.db_status')}</span>
            <div className="flex items-center gap-2 mt-1">
              <span
                className={`w-2 h-2 rounded-full ${
                  health?.db === 'connected' ? 'bg-emerald-500' : 'bg-red-500'
                }`}
              />
              <span className="text-sm font-semibold text-slate-900 dark:text-white">
                {healthLoading ? 'Checking...' : health?.db === 'connected' ? 'Connected' : 'Disconnected'}
              </span>
            </div>
          </div>

          <div className="p-3 bg-slate-50 dark:bg-slate-900/40 rounded-lg border border-slate-100 dark:border-slate-800">
            <span className="text-xs text-slate-500 dark:text-slate-400">{t('app.version')}</span>
            <p className="text-sm font-semibold text-slate-900 dark:text-white mt-1">
              {health?.version || '0.1.0'}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
