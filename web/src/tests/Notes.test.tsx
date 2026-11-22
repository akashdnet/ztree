import { screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { AddNoteModal } from '../components/profile/AddNoteModal';
import { renderWithProviders } from './testUtils';
import * as client from '../api/client';

describe('AddNoteModal Component', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders note form modal with priority selector and category dropdown', () => {
    renderWithProviders(
      <AddNoteModal
        isOpen={true}
        onClose={vi.fn()}
        onSuccess={vi.fn()}
        targetType="person"
        targetId="018f0000-0000-7000-8000-000000000001"
      />
    );

    expect(
      screen.getByPlaceholderText(/Write a note|নোট লিখুন/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Urgent|জরুরি/i)).toBeInTheDocument();
    expect(screen.getByText(/Important|গুরুত্বপূর্ণ/i)).toBeInTheDocument();
    expect(screen.getByText(/Normal|সাধারণ/i)).toBeInTheDocument();
  });

  it('formats @mentions as token @[person:uuid](Name) when selecting candidate', async () => {
    const mockPerson: any = {
      id: '018f0000-0000-7000-8000-000000000088',
      full_name: 'আব্দুর রহিম',
      phones: ['01711000000'],
    };

    vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (typeof url === 'string' && url.includes('/api/v1/persons?q=')) {
        return { items: [mockPerson] } as any;
      }
      return {} as any;
    });

    renderWithProviders(
      <AddNoteModal
        isOpen={true}
        onClose={vi.fn()}
        onSuccess={vi.fn()}
        targetType="person"
        targetId="018f0000-0000-7000-8000-000000000001"
      />
    );

    const textarea = screen.getByPlaceholderText(/Write a note|নোট লিখুন/i);

    // Type text ending with @rahim
    fireEvent.change(textarea, {
      target: { value: 'Meeting with @rahim', selectionStart: 19 },
    });

    // Mention dropdown should show candidate
    await waitFor(() => {
      expect(screen.getByText('আব্দুর রহিম')).toBeInTheDocument();
    });

    // Click candidate
    fireEvent.click(screen.getByText('আব্দুর রহিম'));

    // Textarea value should be formatted into @[person:uuid](Name)
    expect(textarea).toHaveValue(
      'Meeting with @[person:018f0000-0000-7000-8000-000000000088](আব্দুর রহিম) '
    );
  });

  it('submits note with money fields and calls onSuccess', async () => {
    const mockCreatedNote: any = {
      id: '018f0000-0000-7000-8000-000000000077',
      body: 'Lent money for project',
      priority: 'normal',
      category: 'money',
      amount: 5000,
      money_direction: 'given',
      person_id: '018f0000-0000-7000-8000-000000000001',
      created_at: new Date().toISOString(),
    };

    const postSpy = vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (url === '/api/v1/notes') {
        return mockCreatedNote;
      }
      return {} as any;
    });

    const handleSuccess = vi.fn();

    renderWithProviders(
      <AddNoteModal
        isOpen={true}
        onClose={vi.fn()}
        onSuccess={handleSuccess}
        targetType="person"
        targetId="018f0000-0000-7000-8000-000000000001"
      />
    );

    const textarea = screen.getByPlaceholderText(/Write a note|নোট লিখুন/i);
    fireEvent.change(textarea, { target: { value: 'Lent money for project' } });

    // Select money category
    const categorySelect = screen.getByDisplayValue(/General|সাধারণ/i);
    fireEvent.change(categorySelect, { target: { value: 'money' } });

    // Fill amount (amount placeholder is "যেমন: 50000")
    const amountInput = screen.getByPlaceholderText('যেমন: 50000');
    fireEvent.change(amountInput, { target: { value: '5000' } });

    // Click submit
    const submitBtn = screen.getByRole('button', { name: /Post|পোস্ট করুন/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        '/api/v1/notes',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({
            body: 'Lent money for project',
            priority: 'normal',
            category: 'money',
            person_id: '018f0000-0000-7000-8000-000000000001',
            institution_id: null,
            group_id: null,
            due_date: null,
            amount: 5000,
            money_direction: 'given',
          }),
        })
      );
      expect(handleSuccess).toHaveBeenCalledWith(mockCreatedNote);
    });
  });
});
