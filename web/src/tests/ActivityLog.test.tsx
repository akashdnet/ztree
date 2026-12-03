import { screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ActivityLogPage } from '../pages/ActivityLogPage';
import { renderWithProviders } from './testUtils';
import * as client from '../api/client';

describe('ActivityLogPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders activity logs with timestamps, actions, and filter dropdown', async () => {
    vi.spyOn(client.activityApi, 'list').mockResolvedValue({
      items: [
        {
          id: 'log-1',
          created_at: '2026-12-03T12:00:00Z',
          action: 'create',
          entity_type: 'person',
          entity_id: 'p-123',
          summary: 'Created new person record',
          request_id: 'req-abc-1234',
          meta: null,
        },
        {
          id: 'log-2',
          created_at: '2026-12-03T11:55:00Z',
          action: 'add_member',
          entity_type: 'group_member',
          entity_id: 'g-456',
          summary: 'Added member to group',
          request_id: 'req-def-5678',
          meta: null,
        },
      ],
      total: 2,
      limit: 50,
      offset: 0,
    });

    renderWithProviders(<ActivityLogPage />);

    await waitFor(() => {
      expect(screen.getByText('Created new person record')).toBeInTheDocument();
      expect(screen.getByText('Added member to group')).toBeInTheDocument();
    });

    expect(screen.getByText(/Total events|মোট লগ/i)).toBeInTheDocument();

    const filterSelect = screen.getByLabelText(/Filter by Entity|ধরন অনুযায়ী ফিল্টার/i);
    fireEvent.change(filterSelect, { target: { value: 'person' } });

    await waitFor(() => {
      expect(client.activityApi.list).toHaveBeenCalledWith(
        expect.objectContaining({ entity_type: 'person' })
      );
    });
  });
});
