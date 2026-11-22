import { screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { FeedPage } from '../pages/FeedPage';
import { FeedCard } from '../components/feed/FeedCard';
import { renderWithProviders } from './testUtils';
import * as client from '../api/client';

describe('Feed Components and Page', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders FeedCard with clickable mention links and action buttons', () => {
    const mockItem: any = {
      id: 'note-01',
      body: 'আলোচনা হয়েছে @[person:018f0000-0000-7000-8000-000000000002](মাহমুদ হাসান) এর সাথে',
      target_type: 'person',
      target_id: '018f0000-0000-7000-8000-000000000001',
      target_name: 'কবির হোসেন',
      priority: 'important',
      category: 'money',
      amount: 15000,
      money_direction: 'receivable',
      is_pinned: false,
      is_resolved: false,
      created_at: new Date().toISOString(),
    };

    const handlePin = vi.fn();
    const handleResolve = vi.fn();

    renderWithProviders(
      <FeedCard item={mockItem} onPin={handlePin} onResolve={handleResolve} />
    );

    // Target name
    expect(screen.getByText('কবির হোসেন')).toBeInTheDocument();

    // Mention parsed as clickable link
    const mentionLink = screen.getByRole('link', { name: '@মাহমুদ হাসান' });
    expect(mentionLink).toBeInTheDocument();
    expect(mentionLink).toHaveAttribute(
      'href',
      '/persons/018f0000-0000-7000-8000-000000000002'
    );

    // Money amount
    expect(screen.getByText(/15,000/i)).toBeInTheDocument();

    // Pin & Resolve actions
    const pinBtn = screen.getByTitle(/Pin|পিন/i);
    fireEvent.click(pinBtn);
    expect(handlePin).toHaveBeenCalledWith('note-01');

    const resolveBtn = screen.getByTitle(/Resolve|নিষ্পত্তি/i);
    fireEvent.click(resolveBtn);
    expect(handleResolve).toHaveBeenCalledWith('note-01');
  });

  it('renders FeedPage with tabs and loads feed items via API', async () => {
    const mockFeedPage: any = {
      items: [
        {
          id: 'note-feed-01',
          body: 'আজকের মিটিং সফল হয়েছে',
          target_type: 'person',
          target_id: '018f0000-0000-7000-8000-000000000001',
          target_name: 'জাফর ইকবাল',
          priority: 'urgent',
          category: 'meeting',
          is_pinned: false,
          is_resolved: false,
          created_at: new Date().toISOString(),
        },
      ],
      next_cursor: null,
      has_more: false,
    };

    const fetchSpy = vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (typeof url === 'string' && url.includes('/api/v1/feed')) {
        return mockFeedPage;
      }
      if (typeof url === 'string' && url.includes('/locations')) {
        return [];
      }
      return {} as any;
    });

    renderWithProviders(<FeedPage />);

    // Tabs exist
    expect(screen.getByRole('button', { name: /Smart Feed|স্মার্ট ফিড/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^Important$|^গুরুত্বপূর্ণ$/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Latest|সর্বশেষ/i })).toBeInTheDocument();

    // Item rendered
    await waitFor(() => {
      expect(screen.getByText('জাফর ইকবাল')).toBeInTheDocument();
      expect(screen.getByText('আজকের মিটিং সফল হয়েছে')).toBeInTheDocument();
    });

    // Switch tab to Important
    const importantTab = screen.getByRole('button', { name: /^Important$|^গুরুত্বপূর্ণ$/i });
    fireEvent.click(importantTab);

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining('tab=important')
      );
    });
  });
});
