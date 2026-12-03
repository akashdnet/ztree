import { screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { SettingsPage } from '../pages/SettingsPage';
import { renderWithProviders } from './testUtils';
import * as client from '../api/client';

describe('SettingsPage Backup and Restore (§14.2)', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders backup and restore section with export tab default', () => {
    renderWithProviders(<SettingsPage />);

    expect(screen.getByText(/Backup & Restore|ব্যাকআপ ও রিস্টোর/i)).toBeInTheDocument();
    expect(screen.getByText(/Export Encrypted Backup|এনক্রিপ্ট করা ব্যাকআপ ডাউনলোড/i)).toBeInTheDocument();
    expect(screen.getByText(/Restore from Backup|ব্যাকআপ থেকে রিস্টোর করুন/i)).toBeInTheDocument();
    expect(screen.getByText(/Download Backup|ব্যাকআপ ডাউনলোড করুন/i)).toBeInTheDocument();
  });

  it('validates export password length of at least 12 characters', async () => {
    renderWithProviders(<SettingsPage />);

    const passInput = screen.getByTestId('export-password-input');
    const confirmInput = screen.getByTestId('export-password-confirm-input');
    fireEvent.change(passInput, { target: { value: 'shortpass' } });
    fireEvent.change(confirmInput, { target: { value: 'shortpass' } });

    const exportBtn = screen.getByRole('button', { name: /Download Backup|ব্যাকআপ ডাউনলোড করুন/i });
    fireEvent.click(exportBtn);

    await waitFor(() => {
      expect(
        screen.getAllByText(/must be at least 12 characters|কমপক্ষে ১২ অক্ষরের/i).length
      ).toBeGreaterThan(0);
    });
  });

  it('allows switching to restore tab and toggling restore mode', async () => {
    renderWithProviders(<SettingsPage />);

    const restoreTabBtn = screen.getByText(/Restore from Backup|ব্যাকআপ থেকে রিস্টোর করুন/i);
    fireEvent.click(restoreTabBtn);

    expect(screen.getByText(/Merge \(Last-Write-Wins\)|মার্জ করুন/i)).toBeInTheDocument();
    expect(screen.getByText(/Replace \(Full Overwrite\)|সম্পূর্ণ প্রতিস্থাপন/i)).toBeInTheDocument();

    const replaceRadio = screen.getByDisplayValue('replace');
    fireEvent.click(replaceRadio);
    expect(replaceRadio).toBeChecked();
  });

  it('triggers confirmation modal when clicking restore with replace mode', async () => {
    renderWithProviders(<SettingsPage />);

    // Switch to restore tab
    fireEvent.click(screen.getByText(/Restore from Backup|ব্যাকআপ থেকে রিস্টোর করুন/i));

    // Choose replace
    fireEvent.click(screen.getByDisplayValue('replace'));

    // Upload mock file
    const file = new File(['mock content'], 'test.pgb', { type: 'application/octet-stream' });
    const fileInput = screen.getByTestId('backup-file-input');
    fireEvent.change(fileInput, { target: { files: [file] } });

    // Fill passwords using specific test ids
    const decryptPassInput = screen.getByTestId('restore-decrypt-password-input');
    const ownerPassInput = screen.getByTestId('restore-owner-password-input');
    fireEvent.change(decryptPassInput, { target: { value: 'backuppass1234' } });
    fireEvent.change(ownerPassInput, { target: { value: 'ownerpass1234' } });

    const restoreBtn = screen.getByRole('button', { name: /Restore Database|ডেটাবেস রিস্টোর করুন/i });
    fireEvent.submit(restoreBtn.closest('form')!);

    await waitFor(() => {
      expect(
        screen.getByText(/Confirm Complete Database Overwrite|সম্পূর্ণ ডেটাবেস প্রতিস্থাপন নিশ্চিত করুন/i)
      ).toBeInTheDocument();
    });
  });

  it('displays restored counts and breakdown on successful restore', async () => {
    vi.spyOn(client.backupApi, 'restoreBackup').mockResolvedValueOnce({
      status: 'success',
      mode: 'merge',
      rows_restored: 42,
      tables: {
        persons: 12,
        relationships: 15,
        notes: 15,
      },
      restored_at: new Date().toISOString(),
    });

    renderWithProviders(<SettingsPage />);

    fireEvent.click(screen.getByText(/Restore from Backup|ব্যাকআপ থেকে রিস্টোর করুন/i));

    const file = new File(['mock content'], 'test.pgb', { type: 'application/octet-stream' });
    const fileInput = screen.getByTestId('backup-file-input');
    fireEvent.change(fileInput, { target: { files: [file] } });

    const decryptPassInput = screen.getByTestId('restore-decrypt-password-input');
    const ownerPassInput = screen.getByTestId('restore-owner-password-input');
    fireEvent.change(decryptPassInput, { target: { value: 'backuppass1234' } });
    fireEvent.change(ownerPassInput, { target: { value: 'ownerpass1234' } });

    const restoreBtn = screen.getByRole('button', { name: /Restore Database|ডেটাবেস রিস্টোর করুন/i });
    fireEvent.submit(restoreBtn.closest('form')!);

    await waitFor(() => {
      expect(
        screen.getByText(/Database restored successfully|ডেটাবেস সফলভাবে রিস্টোর করা হয়েছে/i)
      ).toBeInTheDocument();
      expect(screen.getByText(/42/)).toBeInTheDocument();
      expect(screen.getByText(/persons: 12/)).toBeInTheDocument();
    });
  });

  it('displays current Ego person and allows changing Ego from Settings', async () => {
    const apiSpy = vi.spyOn(client, 'apiFetch').mockImplementation(async (url, opts) => {
      if (typeof url === 'string' && url.includes('/api/v1/persons?is_self=true')) {
        return {
          items: [{ id: 'ego-1', full_name: 'Owner User', is_self: true }],
        } as any;
      }
      if (typeof url === 'string' && url.includes('/api/v1/persons?q=Karim')) {
        return {
          items: [{ id: 'person-2', full_name: 'Karim Ahmed', occupation: 'Engineer', is_self: false }],
        } as any;
      }
      if (url === '/api/v1/persons/person-2/set-self' && opts?.method === 'POST') {
        return { previous_self_id: 'ego-1', new_self_id: 'person-2' } as any;
      }
      return { status: 'ok', db: 'connected', version: '0.1.0' } as any;
    });

    renderWithProviders(<SettingsPage />);

    await waitFor(() => {
      expect(screen.getByText('Owner User')).toBeInTheDocument();
    });

    const egoSearchInput = screen.getByPlaceholderText(
      /Search person by name or phone to set as Ego|Ego হিসেবে নির্ধারণ করতে/i
    );
    fireEvent.change(egoSearchInput, { target: { value: 'Karim' } });

    await waitFor(() => {
      expect(screen.getByText('Karim Ahmed')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText('Karim Ahmed'));

    const setEgoBtn = screen.getByRole('button', {
      name: /Set as Self \(Ego\)|নিজেকে Ego নির্ধারণ করুন/i,
    });
    fireEvent.click(setEgoBtn);

    await waitFor(() => {
      expect(apiSpy).toHaveBeenCalledWith(
        '/api/v1/persons/person-2/set-self',
        expect.objectContaining({ method: 'POST' })
      );
    });
  });
});
