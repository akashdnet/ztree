import { screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ProfileRelationsTab } from '../components/profile/ProfileRelationsTab';
import { renderWithProviders } from './testUtils';
import * as client from '../api/client';

describe('ProfileRelationsTab Component', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders 5 categories and groups relationships accordingly', async () => {
    const mockGroupedData: any = {
      family: [
        {
          id: 'rel-1',
          source_person_id: '018f0000-0000-7000-8000-000000000001',
          target_person_id: '018f0000-0000-7000-8000-000000000002',
          other_person: {
            id: '018f0000-0000-7000-8000-000000000002',
            full_name: 'ফাতেমা বেগম',
          },
          relation_type: {
            category: 'family',
            name_en: 'Mother',
            name_bn: 'মা',
          },
          my_role_label_en: 'Mother',
          my_role_label_bn: 'মা',
          my_role: 'mother',
          strength: 5,
          status: 'active',
          display_label: 'মা',
        },
      ],
      social: [],
      power: [
        {
          id: 'rel-2',
          source_person_id: '018f0000-0000-7000-8000-000000000001',
          target_person_id: '018f0000-0000-7000-8000-000000000003',
          other_person: {
            id: '018f0000-0000-7000-8000-000000000003',
            full_name: 'কবির চৌধুরী',
          },
          relation_type: {
            category: 'power',
            name_en: 'Mentor',
            name_bn: 'পরামর্শদাতা',
          },
          my_role_label_en: 'Mentor',
          my_role_label_bn: 'পরামর্শদাতা',
          my_role: 'mentor',
          strength: 4,
          status: 'active',
          display_label: 'পরামর্শদাতা',
        },
      ],
      business: [],
      conflict: [],
    };

    vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (typeof url === 'string' && url.includes('/relationships?grouped=true')) {
        return mockGroupedData;
      }
      return {} as any;
    });

    renderWithProviders(
      <ProfileRelationsTab personId="018f0000-0000-7000-8000-000000000001" />
    );

    // Verify category titles
    await waitFor(() => {
      expect(screen.getByText(/Family|পারিবারিক/i)).toBeInTheDocument();
      expect(screen.getByText(/Power|ক্ষমতা ও প্রভাব/i)).toBeInTheDocument();
    });

    // Verify persons in their categories
    expect(screen.getByText('ফাতেমা বেগম')).toBeInTheDocument();
    expect(screen.getByText('কবির চৌধুরী')).toBeInTheDocument();
  });

  it('opens AddRelationshipModal when clicking Add button', async () => {
    vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (typeof url === 'string' && url.includes('/relationships?grouped=true')) {
        return { family: [], social: [], power: [], business: [], conflict: [] } as any;
      }
      if (typeof url === 'string' && url.includes('/relation-types')) {
        return [] as any;
      }
      return {} as any;
    });

    renderWithProviders(
      <ProfileRelationsTab personId="018f0000-0000-7000-8000-000000000001" />
    );

    const addBtn = await screen.findByRole('button', {
      name: /Add Relationship|নতুন সম্পর্ক/i,
    });
    fireEvent.click(addBtn);

    // Modal person search input should open
    await waitFor(() => {
      expect(screen.getByPlaceholderText(/ব্যক্তি খুঁজুন/i)).toBeInTheDocument();
    });
  });
});
