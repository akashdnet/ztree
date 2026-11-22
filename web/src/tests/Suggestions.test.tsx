import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, fireEvent, waitFor } from '@testing-library/react';
import { renderWithProviders } from './testUtils';
import { ReasonChip } from '../components/suggestions/ReasonChip';
import { SuggestionCard } from '../components/suggestions/SuggestionCard';
import { ProfileSuggestionsTab } from '../components/profile/ProfileSuggestionsTab';
import { GroupSuggestionsTab } from '../components/groups/GroupSuggestionsTab';
import * as client from '../api/client';
import type { SuggestionEnvelope } from '../api/client';

describe('Suggestions Components', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  const mockEnvelope: SuggestionEnvelope = {
    key: 'profile_person:1111:2222',
    kind: 'profile_person',
    score: 8.5,
    confidence: 0.85,
    subject: { id: '1111', full_name: 'Subject Person' },
    candidate: {
      id: '2222',
      full_name: 'Candidate User',
      occupation: 'Software Engineer',
      address_detail: 'House 12, Banani, Dhaka',
    },
    reasons: [
      {
        code: 'same_upazila',
        label: 'একই উপজেলা',
        weight: 2.0,
        evidence: { upazila_name: 'Banani' },
      },
      {
        code: 'mutual_aa',
        label: 'সাধারণ পরিচিতি',
        weight: 3.5,
        evidence: { common_neighbors_count: 4 },
      },
    ],
    dismissible: true,
  };

  it('renders ReasonChip with label, weight, and evidence', () => {
    renderWithProviders(<ReasonChip reason={mockEnvelope.reasons[0]} />);
    expect(screen.getByText('একই উপজেলা')).toBeDefined();
    expect(screen.getByText('+2.0')).toBeDefined();
    expect(screen.getByText('Banani')).toBeDefined();
  });

  it('renders SuggestionCard with candidate details, confidence, and reasons', () => {
    const handleDismiss = vi.fn();
    const handleAddRel = vi.fn();

    renderWithProviders(
      <SuggestionCard
        suggestion={mockEnvelope}
        onDismiss={handleDismiss}
        onAddRelationship={handleAddRel}
      />
    );

    expect(screen.getByText('Candidate User')).toBeDefined();
    expect(screen.getByText('Software Engineer')).toBeDefined();
    expect(screen.getByText(/85%/)).toBeDefined();
    expect(screen.getByText('একই উপজেলা')).toBeDefined();

    // Click Dismiss
    const dismissBtn = screen.getByTitle(/Dismiss suggestion|বাদ দিন/i);
    fireEvent.click(dismissBtn);
    expect(handleDismiss).toHaveBeenCalledWith(mockEnvelope.key, mockEnvelope.kind);

    // Click Add Relationship
    const addRelBtn = screen.getByRole('button', { name: /Add Relationship|সম্পর্ক যুক্ত করুন/i });
    fireEvent.click(addRelBtn);
    expect(handleAddRel).toHaveBeenCalledWith(mockEnvelope);
  });

  it('renders family inference badge and inferred role on SuggestionCard', () => {
    const familyEnvelope: SuggestionEnvelope = {
      key: 'family_inference:1111:3333:uncle_aunt',
      kind: 'family_inference',
      score: 9.0,
      confidence: 0.9,
      subject: { id: '1111' },
      candidate: {
        id: '3333',
        full_name: 'Rahim Chacha',
        inferred_type: 'uncle_aunt',
        relation_label: 'চাচা (Paternal Uncle)',
        path: 'Child -> Sibling',
      },
      reasons: [
        {
          code: 'family_inference',
          label: 'যৌক্তিক পারিবারিক অনুমান',
          weight: 4.5,
          evidence: {},
        },
      ],
      dismissible: true,
    };

    renderWithProviders(<SuggestionCard suggestion={familyEnvelope} />);

    expect(screen.getByText('Rahim Chacha')).toBeDefined();
    expect(screen.getByText(/চাচা \(Paternal Uncle\)/)).toBeDefined();
    expect(screen.getByText(/Child -> Sibling/)).toBeDefined();
  });

  it('renders ProfileSuggestionsTab and loads suggestions', async () => {
    vi.spyOn(client, 'apiFetch').mockImplementation(async (url: string) => {
      if (url.includes('/suggestions/person/')) {
        return { items: [mockEnvelope], total: 1 };
      }
      if (url.includes('/predictions/family')) {
        return { items: [], total: 0 };
      }
      if (url.includes('/predictions/links')) {
        return { items: [], total: 0 };
      }
      if (url.includes('/suggestions/person-groups/')) {
        return { items: [], total: 0 };
      }
      return {};
    });

    renderWithProviders(<ProfileSuggestionsTab personId="1111" />);

    await waitFor(() => {
      expect(screen.getByText('Candidate User')).toBeDefined();
    });
  });

  it('renders GroupSuggestionsTab and allows adding member', async () => {
    const groupMemberEnvelope: SuggestionEnvelope = {
      key: 'group_member:group-1:4444',
      kind: 'group_member',
      score: 5.0,
      confidence: 0.7,
      subject: { id: 'group-1' },
      candidate: {
        id: '4444',
        full_name: 'Prospective Member',
      },
      reasons: [
        {
          code: 'spouse',
          label: 'spouse of Anchor Person',
          weight: 5.0,
          evidence: {},
        },
      ],
      dismissible: true,
    };

    const apiFetchSpy = vi.spyOn(client, 'apiFetch').mockImplementation(async (url: string, opts?: any) => {
      if (url.includes('/suggestions/group/')) {
        return { items: [groupMemberEnvelope], total: 1 };
      }
      if (url.includes('/members') && opts?.method === 'POST') {
        return { id: 'gm-1', group_id: 'group-1', person_id: '4444' };
      }
      return {};
    });

    const onMemberAdded = vi.fn();
    renderWithProviders(
      <GroupSuggestionsTab groupId="group-1" onMemberAdded={onMemberAdded} />
    );

    await waitFor(() => {
      expect(screen.getByText('Prospective Member')).toBeDefined();
    });

    const addBtn = screen.getByRole('button', { name: /Add to Group|গ্রুপে যুক্ত করুন/i });
    fireEvent.click(addBtn);

    await waitFor(() => {
      expect(apiFetchSpy).toHaveBeenCalledWith(
        '/api/v1/groups/group-1/members',
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify({ person_id: '4444' }),
        })
      );
      expect(onMemberAdded).toHaveBeenCalled();
    });
  });
});
