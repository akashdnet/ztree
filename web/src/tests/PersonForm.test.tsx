import { screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { PersonFormModal } from '../components/persons/PersonFormModal';
import { DuplicateWarningBanner } from '../components/persons/DuplicateWarningBanner';
import { renderWithProviders } from './testUtils';
import * as client from '../api/client';

describe('PersonForm and Duplicate Detection Components', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders duplicate warning banner with matched person, score percentage, and reasons', () => {
    const mockDuplicates: any[] = [
      {
        person: {
          id: '018f0000-0000-7000-8000-000000000002',
          full_name: 'আনিসুর রহমান',
          phones: ['+8801711223344'],
        },
        score: 0.85,
        reasons: ['name_fuzzy (0.90)', 'exact_phone'],
      },
    ];

    renderWithProviders(<DuplicateWarningBanner duplicates={mockDuplicates} />);

    expect(screen.getByText(/Potential duplicate person found!|সম্ভাব্য ডুপ্লিকেট ব্যক্তি পাওয়া গেছে!/i)).toBeInTheDocument();
    expect(screen.getByText('আনিসুর রহমান')).toBeInTheDocument();
    expect(screen.getByText('85% মিল')).toBeInTheDocument();
    expect(screen.getByText('name_fuzzy (0.90)')).toBeInTheDocument();
  });

  it('renders PersonFormModal inputs and triggers duplicate check when typing name', async () => {
    const checkDupSpy = vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (typeof url === 'string' && url.includes('/duplicate-check')) {
        return [
          {
            person: {
              id: '018f0000-0000-7000-8000-000000000003',
              full_name: 'কাজী নজরুল ইসলাম',
              phones: ['01811223344'],
            },
            score: 0.95,
            reasons: ['name_exact'],
          },
        ] as any;
      }
      if (typeof url === 'string' && url.includes('/locations')) {
        return [] as any;
      }
      return {} as any;
    });

    const handleSuccess = vi.fn();
    const handleClose = vi.fn();

    renderWithProviders(
      <PersonFormModal
        isOpen={true}
        onClose={handleClose}
        onSuccess={handleSuccess}
      />
    );

    const nameInput = screen.getByPlaceholderText('সম্পূর্ণ নাম লিখুন');
    expect(nameInput).toBeInTheDocument();

    fireEvent.change(nameInput, { target: { value: 'কাজী নজরুল ইসলাম' } });

    await waitFor(
      () => {
        expect(checkDupSpy).toHaveBeenCalledWith(
          '/api/v1/persons/duplicate-check',
          expect.objectContaining({
            method: 'POST',
          })
        );
      },
      { timeout: 1500 }
    );

    await waitFor(() => {
      expect(screen.getByText('95% মিল')).toBeInTheDocument();
    });
  });

  it('submits valid person and calls onSuccess callback', async () => {
    const mockCreatedPerson: any = {
      id: '018f0000-0000-7000-8000-000000000099',
      full_name: 'নতুন টেস্ট ব্যক্তি',
      phones: ['01700000000'],
      is_self: false,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (typeof url === 'string' && url.includes('/duplicate-check')) {
        return [] as any;
      }
      if (typeof url === 'string' && url.includes('/locations')) {
        return [] as any;
      }
      if (url === '/api/v1/persons') {
        return mockCreatedPerson;
      }
      return {} as any;
    });

    const handleSuccess = vi.fn();
    const handleClose = vi.fn();

    renderWithProviders(
      <PersonFormModal
        isOpen={true}
        onClose={handleClose}
        onSuccess={handleSuccess}
      />
    );

    const nameInput = screen.getByPlaceholderText('সম্পূর্ণ নাম লিখুন');
    expect(screen.queryByLabelText(/Self \(Ego\)|আমি নিজে/i)).not.toBeInTheDocument();
    fireEvent.change(nameInput, { target: { value: 'নতুন টেস্ট ব্যক্তি' } });

    const phoneInput = screen.getByPlaceholderText(/01711\.\.\., \+88018\.\.\./i);
    fireEvent.change(phoneInput, { target: { value: '01700000000' } });

    const submitBtn = screen.getByRole('button', { name: /সংরক্ষণ করুন|Save/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(handleSuccess).toHaveBeenCalledWith(mockCreatedPerson);
    });
  });
});
