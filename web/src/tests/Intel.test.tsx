import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, fireEvent, waitFor } from '@testing-library/react';
import { renderWithProviders } from './testUtils';
import { ProfileInsightsTab } from '../components/profile/ProfileInsightsTab';
import { ProfileDossierTab } from '../components/profile/ProfileDossierTab';
import { MergeWizardModal } from '../components/intel/MergeWizardModal';
import * as client from '../api/client';
import type {
  DossierResponse,
  DuplicateCandidatePair,
  PersonBehavioralMetricsResponse,
  TimePatternsResponse,
} from '../api/client';

describe('Intel, Behavioral Insights, Dossier & Merge Wizard', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  const mockMetrics: PersonBehavioralMetricsResponse = {
    person_id: '11111111-1111-1111-1111-111111111111',
    reliability: {
      value: 66.67,
      label: null,
      n: 4,
      confidence: 'medium',
      explanation: '৩টি প্রতিশ্রুতি রক্ষিত, ১টি ভঙ্গ/মেয়াদোত্তীর্ণ',
      evidence: [
        { note_id: 'n1', due_date: '2026-01-10', status: 'kept' },
      ],
    },
    loyalty_volatility: {
      value: 15.2,
      label: null,
      n: 2,
      confidence: 'low',
      explanation: 'গত এক বছরে সম্পর্কের স্থিতিশীলতা উচ্চ',
      evidence: [],
    },
    conflict_proneness: {
      value: 20.0,
      label: null,
      n: 5,
      confidence: 'medium',
      explanation: 'সক্রিয় বিরোধ: ১/৪',
      evidence: [{ conflict_edges: 1, total_edges: 4 }],
    },
    unstable_triangles: {
      value: 1.0,
      label: null,
      n: 1,
      confidence: 'high',
      explanation: '১টি দ্বৈত আনুগত্য / অস্থিতিশীল ত্রিভুজে জড়িত',
      evidence: [],
    },
    defection_signal: {
      value: 5.0,
      label: 'FLAGGED',
      n: 2,
      confidence: 'medium',
      explanation: 'দলবদল ঝুঁকি স্কোর: ৫.০',
      evidence: [{ type: 'strength_drop_in_group', points: 2.0 }],
    },
    influence_velocity: {
      value: 0.25,
      label: 'rising',
      n: 6,
      confidence: 'medium',
      explanation: 'প্রভাব বৃদ্ধি পাচ্ছে (+২৫%)',
      evidence: [{ current_influence: 12.5, mentions_90d: 4 }],
    },
  };

  const mockTimePatterns: TimePatternsResponse = {
    person_patterns: [
      {
        person_id: '11111111-1111-1111-1111-111111111111',
        person_name: 'Test Subject',
        total_notes: 12,
        peak_month: 3,
        peak_month_name: 'March',
        peak_month_name_bn: 'মার্চ',
        peak_weekday: 4,
        peak_weekday_name: 'Friday',
        peak_weekday_name_bn: 'শুক্রবার',
        notes_by_month: { 3: 8, 4: 4 },
        notes_by_weekday: { 4: 7, 0: 5 },
        has_sufficient_data: true,
      },
    ],
    sync_activity_pairs: [
      {
        person_a: {
          id: '11111111-1111-1111-1111-111111111111',
          full_name: 'Test Subject',
          occupation: 'Leader',
          photo_thumb_url: null,
          is_ego: true,
        },
        person_b: {
          id: '22222222-2222-2222-2222-222222222222',
          full_name: 'Sync Partner',
          occupation: 'Manager',
          photo_thumb_url: null,
          is_ego: false,
        },
        days_a_count: 5,
        days_b_count: 5,
        shared_days_count: 4,
        jaccard: 0.6667,
        score: 0.2667,
        shared_dates: ['2026-05-01', '2026-05-02'],
      },
    ],
  };

  const mockDossier: DossierResponse = {
    person_id: '11111111-1111-1111-1111-111111111111',
    person_name: 'Test Subject',
    algo_version: 1,
    input_hash: 'abcdef1234567890abcdef1234567890abcdef12',
    generated_at: '2026-11-23T00:00:00Z',
    from_cache: true,
    sections: [
      {
        key: 'overview',
        title_en: 'Overview & Identity',
        title_bn: 'পরিচয় ও সাধারণ বিবরণ',
        statements: [
          {
            key: 'identity_location',
            text_en: 'Test Subject works as Leader based in Feni.',
            text_bn: 'টেস্ট সাবজেক্ট ফেনীতে কর্মরত।',
            evidence: [
              {
                kind: 'person',
                id: '11111111-1111-1111-1111-111111111111',
                snippet: 'Test Subject Profile',
                metadata: {},
              },
            ],
          },
        ],
      },
      {
        key: 'relationships',
        title_en: 'Relationship Dynamics',
        title_bn: 'সম্পর্কের গতিপ্রকৃতি',
        statements: [
          {
            key: 'relationship_counts',
            text_en: 'Total relationships breakdown: 4 edges.',
            text_bn: 'মোট সম্পর্কের সংখ্যা: ৪টি।',
            evidence: [{ kind: 'relationship', id: null, snippet: '4 edges', metadata: {} }],
          },
        ],
      },
      {
        key: 'behavior',
        title_en: 'Behavioral Analysis',
        title_bn: 'আচরণ ও মনস্তাত্ত্বিক বিশ্লেষণ',
        statements: [
          {
            key: 'metric_reliability',
            text_en: 'Reliability: 66.67%.',
            text_bn: 'নির্ভরযোগ্যতা: ৬৬.৬৭%।',
            evidence: [{ kind: 'metric', id: 'reliability', snippet: 'n=4', metadata: {} }],
          },
        ],
      },
      {
        key: 'notes_highlights',
        title_en: 'Notes & Intelligence Highlights',
        title_bn: 'গুরুত্বপূর্ণ নোট ও গোয়েন্দা নির্যাস',
        statements: [
          {
            key: 'urgent_unresolved_notes',
            text_en: '1 high-priority unresolved note.',
            text_bn: '১টি উচ্চ-অগ্রাধিকারমূলক অমীমাংসিত নোট।',
            evidence: [{ kind: 'note', id: 'n1', snippet: 'Urgent task snippet', metadata: {} }],
          },
        ],
      },
      {
        key: 'alerts',
        title_en: 'Threat & Risk Alerts',
        title_bn: 'হুমকি ও ঝুঁকি বিশ্লেষণ',
        statements: [
          {
            key: 'alert_defection_flagged',
            text_en: 'CRITICAL: Defection signal triggered.',
            text_bn: 'সতর্কতা: দলবদল ঝুঁকি সংকেত সক্রিয়।',
            evidence: [{ kind: 'alert', id: 'def', snippet: 'Defection signal', metadata: {} }],
          },
        ],
      },
      {
        key: 'open_followups',
        title_en: 'Open Follow-ups & Deadlines',
        title_bn: 'বকেয়া ও আসন্ন ফলো-আপ',
        statements: [
          {
            key: 'followups_due_soon',
            text_en: '1 commitment due soon.',
            text_bn: '১টি প্রতিশ্রুতি আসন্ন।',
            evidence: [{ kind: 'note', id: 'n2', snippet: 'Due in 3 days', metadata: {} }],
          },
        ],
      },
    ],
  };

  const mockDupPair: DuplicateCandidatePair = {
    key: 'dup:1111:2222',
    person_a: {
      id: '11111111-1111-1111-1111-111111111111',
      full_name: 'Original Person',
      occupation: 'Merchant',
      photo_thumb_url: null,
      is_ego: false,
    },
    person_b: {
      id: '22222222-2222-2222-2222-222222222222',
      full_name: 'Duplicate Person',
      occupation: 'Merchant',
      photo_thumb_url: null,
      is_ego: false,
    },
    score: 0.85,
    reasons: [
      { code: 'phone_match', label: 'ফোন নম্বর একই', detail: '01819000000' },
      { code: 'same_location', label: 'একই উপজেলা ও গ্রাম', detail: 'Feni Sadar' },
    ],
  };

  it('renders ProfileInsightsTab with 6 behavioral metrics and time patterns', async () => {
    vi.spyOn(client, 'apiFetch').mockImplementation(async (url: string) => {
      if (url.includes('/metrics')) return mockMetrics;
      if (url.includes('/time-patterns')) return mockTimePatterns;
      throw new Error(`Unexpected url ${url}`);
    });

    renderWithProviders(<ProfileInsightsTab personId={mockMetrics.person_id} />);

    await waitFor(() => {
      expect(screen.getByText('66.67%')).toBeDefined();
      expect(screen.getByText('15.2%')).toBeDefined();
      expect(screen.getByText('20%')).toBeDefined();
      expect(screen.getByText('FLAGGED')).toBeDefined();
      expect(screen.getByText('+25%')).toBeDefined();
      // Low-sample badge for loyalty volatility (n=2 < 3)
      expect(screen.getAllByText(/অপর্যাপ্ত তথ্য|n < 3/i).length).toBeGreaterThan(0);
      // Peak time patterns
      expect(screen.getByText(/মার্চ|March/)).toBeDefined();
      expect(screen.getByText(/শুক্রবার|Friday/)).toBeDefined();
    });
  });

  it('renders ProfileDossierTab with 6 sections, cached badge, hash, and evidence links', async () => {
    vi.spyOn(client, 'apiFetch').mockResolvedValue(mockDossier);

    renderWithProviders(<ProfileDossierTab personId={mockDossier.person_id} />);

    await waitFor(() => {
      expect(screen.getAllByText(/ডোসিয়ার|Dossier/i).length).toBeGreaterThan(0);
      expect(screen.getByText(/abcdef123456/i)).toBeDefined();
      // Sections
      expect(screen.getByText(/পরিচয় ও সাধারণ বিবরণ|Overview & Identity/i)).toBeDefined();
      expect(screen.getByText(/সম্পর্কের গতিপ্রকৃতি|Relationship Dynamics/i)).toBeDefined();
      expect(screen.getByText(/আচরণ ও মনস্তাত্ত্বিক বিশ্লেষণ|Behavioral Analysis/i)).toBeDefined();
      expect(screen.getByText(/গুরুত্বপূর্ণ নোট ও গোয়েন্দা নির্যাস|Notes & Intelligence Highlights/i)).toBeDefined();
      expect(screen.getByText(/হুমকি ও ঝুঁকি বিশ্লেষণ|Threat & Risk Alerts/i)).toBeDefined();
      expect(screen.getByText(/বকেয়া ও আসন্ন ফলো-আপ|Open Follow-ups & Deadlines/i)).toBeDefined();
      // Evidence snippets
      expect(screen.getByText('Urgent task snippet')).toBeDefined();
    });
  });

  it('renders MergeWizardModal, swaps primary/secondary, and confirms merge', async () => {
    const handleClose = vi.fn();
    const handleMerged = vi.fn();
    const mockPost = vi.spyOn(client, 'apiFetch').mockResolvedValue({
      primary_id: mockDupPair.person_a.id,
      secondary_id: mockDupPair.person_b.id,
      status: 'merged',
      message: 'Merged successfully',
    });

    renderWithProviders(
      <MergeWizardModal
        isOpen={true}
        pair={mockDupPair}
        onClose={handleClose}
        onMerged={handleMerged}
      />
    );

    expect(screen.getByText('Original Person')).toBeDefined();
    expect(screen.getByText('Duplicate Person')).toBeDefined();
    expect(screen.getByText('ফোন নম্বর একই')).toBeDefined();

    // Click swap
    const swapBtn = screen.getByText(/প্রাধান্য অদলবদল/i);
    fireEvent.click(swapBtn);

    // Click confirm merge
    const confirmBtn = screen.getByText(/মার্জ নিশ্চিত করুন|Confirm Merge/i);
    fireEvent.click(confirmBtn);

    await waitFor(() => {
      expect(mockPost).toHaveBeenCalled();
      expect(handleMerged).toHaveBeenCalled();
      expect(handleClose).toHaveBeenCalled();
    });
  });
});
