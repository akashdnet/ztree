import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useQuery } from '@tanstack/react-query';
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
} from 'lucide-react';
import { apiFetch, type UserResponse } from '../api/client';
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
