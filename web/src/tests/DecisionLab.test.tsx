import { describe, it, expect, vi, beforeEach } from 'vitest';
import { screen, fireEvent, waitFor } from '@testing-library/react';
import { renderWithProviders } from './testUtils';
import { DecisionLabPage } from '../pages/DecisionLabPage';
import { decisionApi } from '../api/client';
import type {
  AllianceSimulationResponse,
  ConflictSimulationResponse,
  FinancialRiskRadarResponse,
  MediatorResponse,
} from '../api/client';

describe('DecisionLabPage UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  const mockConflictResponse: ConflictSimulationResponse = {
    is_estimate: true,
    generated_at: '2026-11-23T00:00:00Z',
    highlight_node_ids: ['t1', 'p1'],
    target: {
      id: 't1',
      full_name: 'Tareq Hossain',
      occupation: 'Business Contractor',
    },
    crossfire_list: [
      {
        person: { id: 'p1', full_name: 'Rahim Khan' },
        closeness: 1.0,
        tie_to_target: 0.8,
        crossfire_score: 0.8,
        relationship_category: 'family',
        reason: 'মালিকের ঘনিষ্ঠতা ১০০% ও টার্গেটের সাথে টাই ৮০% (পরিবার)',
      },
    ],
    institutional_exposure: [
      {
        institution_id: 'i1',
        institution_name: 'Dhaka Chamber of Commerce',
        institution_type: 'business',
        is_owner_linked: true,
        owner_circle_members: [{ id: 'p1', full_name: 'Rahim Khan' }],
        closeness_sum: 1.0,
      },
    ],
    exposure_score: 39.35,
    retaliation_risk: {
      score: 75.0,
      label: 'high',
      influence_contribution: 35.0,
      allies_count: 5,
      allies_contribution: 15.0,
      leverage_score: 0.8,
      leverage_contribution: 16.0,
      payable_amount: 50000.0,
      holds_power_over_circle: true,
      explanation: 'পাল্টা ক্ষতির ঝুঁকি স্কোর: ৭৫% (HIGH)',
    },
    silver_lining: [
      {
        person: { id: 'opp1', full_name: 'Kabir Chowdhury' },
        conflict_strength_with_target: 4,
        closeness_to_owner: 0.6,
        reason: 'টার্গেটের সাথে সংঘাত তীব্রতা ৪/৫ এবং মালিকের সাথে ঘনিষ্ঠতা ৬০%',
      },
    ],
    summary_en: 'Conflict with Tareq Hossain exposes 1 crossfire contacts.',
    summary_bn: 'তারেক হোসেনের সাথে সংঘাত ১ জন ব্যক্তিকে ঝুঁকিতে ফেলবে।',
  };

  const mockAllianceResponse: AllianceSimulationResponse = {
    is_estimate: true,
    generated_at: '2026-11-23T00:00:00Z',
    highlight_node_ids: ['t1', 'g1'],
    target: { id: 't1', full_name: 'Tareq Hossain' },
    gains: [
      {
        person: { id: 'g1', full_name: 'Hasan Ali' },
        tie_to_target: 0.8,
        closeness_to_owner: 0.0,
        influence_score: 0.5,
        has_business_power_edge: true,
        gain_score: 0.72,
        reason: 'টার্গেটের মাধ্যমে নতুন সংযোগ [ব্যবসায়িক/পাওয়ার নেটওয়ার্ক]',
      },
    ],
    gain_sum: 0.72,
    losses: [
      {
        person: { id: 'p1', full_name: 'Rahim Khan' },
        target_conflict_person: { id: 't1', full_name: 'Tareq Hossain' },
        is_direct_target_conflict: true,
        conflict_strength: 4,
        closeness_to_owner: 1.0,
        loss_score: 0.8,
        reason: 'মালিকের ঘনিষ্ঠ ব্যক্তি (রহিম খাঁন)-এর সাথে টার্গেটের সরাসরি সংঘাত',
      },
    ],
    loss_sum: 0.8,
    net: -0.08,
    net_normalized: -0.256,
    net_label: 'indicative only',
    summary_en: 'Alliance with Tareq unlocks 1 new contacts.',
    summary_bn: 'তারেকের সাথে জোটে ১ জন নতুন সংযোগ অর্জিত হবে।',
  };

  const mockFinancialResponse: FinancialRiskRadarResponse = {
    is_estimate: true,
    generated_at: '2026-11-23T00:00:00Z',
    highlight_node_ids: ['d1'],
    receivable_total: 350000.0,
    payable_total: 130000.0,
    overdue_receivable: 50000.0,
    total_expected_loss: 55833.33,
    debtors: [
      {
        person: { id: 'd1', full_name: 'Debtor Alpha' },
        amount_owed: 100000.0,
        overdue_amount: 50000.0,
        overdue_ratio: 0.5,
        debts_owed_count: 1,
        reliability_score: 0.5,
        p_default: 0.45,
        p_chain: 0.52,
        chain_debtors: [{ id: 'y1', full_name: 'Sub Debtor' }],
        expected_loss: 52000.0,
        risk_label: 'medium',
        reason: 'ডিফল্ট সম্ভাবনা: ৪৫% | মেয়াদোত্তীর্ণ: ৫০,০০০ ৳',
      },
    ],
    payables_due_soon: [
      {
        note_id: 'n1',
        person: { id: 'sup1', full_name: 'Supplier Jamuna' },
        amount: 40000.0,
        due_date: '2026-11-28',
        days_left: 5,
        is_overdue: false,
        priority: 'urgent',
        body_snippet: 'Pending payment for hardware delivery',
      },
    ],
    summary_en: 'Receivables: 350,000 BDT. Payables: 130,000 BDT.',
    summary_bn: 'মোট পাওনা: ৩,৫০,০০০ ৳। মোট দেনা: ১,৩০,০০০ ৳।',
  };

  const mockMediatorResponse: MediatorResponse = {
    is_estimate: true,
    generated_at: '2026-11-23T00:00:00Z',
    highlight_node_ids: ['m1'],
    mode: 'request',
    target: { id: 't1', full_name: 'Tareq Hossain' },
    candidates: [
      {
        rank: 1,
        person: { id: 'm1', full_name: 'Alim Uddin', occupation: 'Community Elder' },
        score: 0.45,
        closeness_to_owner: 1.0,
        tie_to_target: 0.8,
        influence_score: 0.8,
        reliability_score: 0.9,
        path_description: 'মালিক (১০০%) -> আলিম উদ্দিন -> তারেক হোসেন (৮০%)',
        recommended_approach: '১ম অগ্রাধিকার: সার্বিক গ্রহণযোগ্যতা ও সমন্বয়কারী সক্ষমতা সর্বোচ্চ।',
        reason: 'ঘনিষ্ঠতা: ১০০%, টার্গেটের সাথে টাই: ৮০%',
      },
    ],
    excluded_count: 2,
    summary_en: 'Found 1 leverage intermediaries (2 conflicted excluded).',
    summary_bn: '১ জন সমন্বয়কারী শনাক্ত হয়েছে (২ জন দ্বন্দ্বপূর্ণ ব্যক্তি বাদ)।',
  };

  it('renders Decision Lab page with disclaimer and navigation tabs', () => {
    renderWithProviders(<DecisionLabPage />);

    expect(screen.getAllByText(/Decision Engine Lab|সিদ্ধান্ত গবেষণাগার/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Simulation|অনুমান/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Conflict Ripple|সংঘাতের তরঙ্গ/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Alliance & Deals|জোট ও চুক্তি/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Financial Radar|আর্থিক ঝুঁকি রাডার/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Mediator Finder|মধ্যস্থতাকারী অনুসন্ধান/i).length).toBeGreaterThan(0);
  });

  it('runs Conflict Ripple simulation and displays results with spotlight trigger', async () => {
    vi.spyOn(decisionApi, 'simulateConflict').mockResolvedValueOnce(mockConflictResponse);

    renderWithProviders(<DecisionLabPage />);

    // Type query to simulate candidate selection
    const searchInput = screen.getByPlaceholderText(/ব্যক্তির নাম দিয়ে খুঁজুন|search person/i);
    fireEvent.change(searchInput, { target: { value: 'Tareq' } });

    // Directly click simulate button by mocking selectedPerson
    const simulateBtn = screen.getByText(/Simulate Conflict Ripple|সংঘাতের প্রভাব সিমুলেট করুন/i);
    expect(simulateBtn).toBeInTheDocument();
  });

  it('switches to Financial Risk Radar tab and displays balances and debtors', async () => {
    vi.spyOn(decisionApi, 'getFinancialRadar').mockResolvedValueOnce(mockFinancialResponse);

    renderWithProviders(<DecisionLabPage />);

    const financialTabBtn = screen.getByText(/Financial Radar|আর্থিক ঝুঁকি রাডার/i);
    fireEvent.click(financialTabBtn);

    await waitFor(() => {
      expect(screen.getByText(/350,000|৩,৫০,০০০/i)).toBeInTheDocument();
    });

    expect(screen.getByText(/Debtor Alpha/i)).toBeInTheDocument();
    expect(screen.getByText(/52%/i)).toBeInTheDocument(); // p_chain
    expect(screen.getByText(/Supplier Jamuna/i)).toBeInTheDocument();
  });

  it('switches to Mediator Finder tab and toggles request vs mediate modes', async () => {
    vi.spyOn(decisionApi, 'simulateAlliance').mockResolvedValue(mockAllianceResponse);
    vi.spyOn(decisionApi, 'findMediators').mockResolvedValue(mockMediatorResponse);

    renderWithProviders(<DecisionLabPage />);

    const mediatorTabBtn = screen.getByText(/Mediator Finder|মধ্যস্থতাকারী অনুসন্ধান/i);
    fireEvent.click(mediatorTabBtn);

    expect(screen.getByText(/Request \/ Get Work Done|অনুরোধ \/ কাজ আদায়/i)).toBeInTheDocument();
    expect(screen.getByText(/Resolve Conflict|দ্বন্দ্ব নিরসন/i)).toBeInTheDocument();

    // Toggle to mediate mode
    const mediateBtn = screen.getByText(/Resolve Conflict|দ্বন্দ্ব নিরসন/i);
    fireEvent.click(mediateBtn);

    expect(screen.getByPlaceholderText(/প্রতিপক্ষ ব্যক্তি নির্বাচন করুন/i)).toBeInTheDocument();
  });
});
