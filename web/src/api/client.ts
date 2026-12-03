import type { components } from './schema';

export type Schemas = components['schemas'];
export type PersonResponse = Schemas['PersonResponse'] & {
  social_profiles?: any;
};
export type RelationshipResponse = Schemas['RelationshipResponse'];
export type InstitutionResponse = Schemas['InstitutionResponse'];
export type GroupResponse = Schemas['GroupResponse'];
export type NoteResponse = Schemas['NoteResponse'];
export type FeedItemResponse = Schemas['FeedItemResponse'];
export type OmniSearchResponse = Schemas['OmniSearchResponse'];
export type UserResponse = Schemas['UserResponse'];
export type TokenResponse = Schemas['TokenResponse'];

export interface LocationNode {
  id: number;
  name_en: string;
  name_bn: string;
  level: string; // division | district | upazila
  children?: LocationNode[];
}

export interface RelationTypeItem {
  id: string;
  category: 'family' | 'social' | 'power' | 'business' | 'conflict';
  label_bn: string;
  label_en: string;
  inverse_id?: string | null;
  default_strength: number;
  description_bn?: string;
}

export interface GraphNode {
  id: string;
  label: string;
  category: string | null;
  is_ego: boolean;
  photo_thumb_key: string | null;
  photo_thumb_url: string | null;
  occupation: string | null;
}

export interface GraphEdge {
  source: string;
  target: string;
  weight: number;
  category: string;
  status: string;
  strength: number;
  type_code: string;
  label: string | null;
  rel_id: string | null;
}

export interface EgoGraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  truncated: boolean;
  center_id: string;
}

export interface ExpandResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface PathResponse {
  path_nodes: GraphNode[];
  path_edges: GraphEdge[];
  total_weight: number;
  found: boolean;
  mode: string;
}

export interface FamilyMember {
  id: string;
  full_name: string;
  role_label: string | null;
  photo_thumb_key: string | null;
  photo_thumb_url: string | null;
}

export interface FamilyGroupNode {
  id: string;
  name: string;
  kind: string;
  members: FamilyMember[];
  children: FamilyGroupNode[];
}

export interface FamilyGraphResponse {
  root: FamilyGroupNode;
}

export interface SuggestionReason {
  code: string;
  label: string;
  weight: number;
  evidence: Record<string, any>;
}

export interface SuggestionEnvelope {
  key: string;
  kind: string;
  score: number;
  confidence: number;
  subject: Record<string, any>;
  candidate: Record<string, any>;
  reasons: SuggestionReason[];
  dismissible: boolean;
}

export interface SuggestionListResponse {
  items: SuggestionEnvelope[];
  total: number;
}

export interface DismissRequest {
  kind: string;
  key: string;
  payload?: Record<string, any>;
}

export interface DismissResponse {
  id: string;
  key: string;
  kind: string;
  status: string;
}

// Intel, Alerts & Dossier (§12)
export interface AlertPersonInfo {
  id: string;
  full_name: string;
  occupation: string | null;
  photo_thumb_url: string | null;
  is_ego: boolean;
}

export interface DoubleAgentAlert {
  key: string;
  person_x: AlertPersonInfo;
  person_a: AlertPersonInfo;
  person_b: AlertPersonInfo;
  strength_a: number;
  strength_b: number;
  conflict_strength: number;
  severity: 'high' | 'medium';
  severity_score: number;
  is_owner_involved: boolean;
}

export interface OpponentNeighbor {
  person: AlertPersonInfo;
  closeness: number;
  strength: number;
  contribution: number;
}

export interface OpponentCircleRiskAlert {
  key: string;
  opponent: AlertPersonInfo;
  conflict_strength: number;
  total_risk: number;
  infiltrated_neighbors: OpponentNeighbor[];
}

export interface AutoClusterAlert {
  key: string;
  community_id: number;
  size: number;
  members: AlertPersonInfo[];
  suggested_name: string;
  suggested_kind: string;
  coverage_ratio: number;
}

export interface AlertsResponse {
  double_agents: DoubleAgentAlert[];
  opponent_risks: OpponentCircleRiskAlert[];
  auto_clusters: AutoClusterAlert[];
  total_alerts: number;
}

export interface StressClusterEdge {
  source: string;
  target: string;
  category: string;
  status: string;
  strength: number;
}

export interface StressClusterItem {
  key: string;
  size: number;
  severity: number;
  urgent_unresolved_count: number;
  negative_notes_count: number;
  members: AlertPersonInfo[];
  edges: StressClusterEdge[];
}

export interface StressClusterResponse {
  clusters: StressClusterItem[];
  total_clusters: number;
}

export interface DuplicatePairReason {
  code: string;
  label: string;
  detail: string | null;
}

export interface DuplicateCandidatePair {
  key: string;
  person_a: AlertPersonInfo;
  person_b: AlertPersonInfo;
  score: number;
  reasons: DuplicatePairReason[];
}

export interface DuplicateCandidatesResponse {
  items: DuplicateCandidatePair[];
  total: number;
}

export interface MergeRequest {
  secondary_id: string;
}

export interface MergeResponse {
  primary_id: string;
  secondary_id: string;
  status: string;
  message: string;
}

export interface MetricItem {
  value: number | null;
  label: string | null;
  n: number;
  confidence: 'low' | 'medium' | 'high';
  explanation: string;
  evidence: Array<Record<string, any>>;
}

export interface PersonBehavioralMetricsResponse {
  person_id: string;
  reliability: MetricItem;
  loyalty_volatility: MetricItem;
  conflict_proneness: MetricItem;
  unstable_triangles: MetricItem;
  defection_signal: MetricItem;
  influence_velocity: MetricItem;
}

export interface PersonTimePattern {
  person_id: string;
  person_name: string;
  total_notes: number;
  peak_month: number | null;
  peak_month_name: string | null;
  peak_month_name_bn: string | null;
  peak_weekday: number | null;
  peak_weekday_name: string | null;
  peak_weekday_name_bn: string | null;
  notes_by_month: Record<number, number>;
  notes_by_weekday: Record<number, number>;
  has_sufficient_data: boolean;
}

export interface SyncActivityPair {
  person_a: AlertPersonInfo;
  person_b: AlertPersonInfo;
  days_a_count: number;
  days_b_count: number;
  shared_days_count: number;
  jaccard: number;
  score: number;
  shared_dates: string[];
}

export interface TimePatternsResponse {
  person_patterns: PersonTimePattern[];
  sync_activity_pairs: SyncActivityPair[];
}

export interface DossierEvidence {
  kind: string;
  id: string | null;
  snippet: string | null;
  metadata: Record<string, any>;
}

export interface DossierStatement {
  key: string;
  text_en: string;
  text_bn: string;
  evidence: DossierEvidence[];
}

export interface DossierSection {
  key: string;
  title_en: string;
  title_bn: string;
  statements: DossierStatement[];
}

export interface DossierResponse {
  person_id: string;
  person_name: string;
  algo_version: number;
  input_hash: string;
  generated_at: string;
  from_cache: boolean;
  sections: DossierSection[];
}

export interface DecisionPersonInfo {
  id: string;
  full_name: string;
  occupation?: string | null;
  photo_thumb_url?: string | null;
  is_ego?: boolean;
}

export interface CrossfirePerson {
  person: DecisionPersonInfo;
  closeness: number;
  tie_to_target: number;
  crossfire_score: number;
  relationship_category: string;
  reason: string;
}

export interface InstitutionExposure {
  institution_id: string;
  institution_name: string;
  institution_type: string;
  is_owner_linked: boolean;
  owner_circle_members: DecisionPersonInfo[];
  closeness_sum: number;
}

export interface RetaliationRisk {
  score: number;
  label: 'low' | 'medium' | 'high';
  influence_contribution: number;
  allies_count: number;
  allies_contribution: number;
  leverage_score: number;
  leverage_contribution: number;
  payable_amount: number;
  holds_power_over_circle: boolean;
  explanation: string;
}

export interface SilverLiningOpponent {
  person: DecisionPersonInfo;
  conflict_strength_with_target: number;
  closeness_to_owner: number;
  reason: string;
}

export interface ConflictSimulationResponse {
  is_estimate: boolean;
  generated_at: string;
  highlight_node_ids: string[];
  target: DecisionPersonInfo;
  crossfire_list: CrossfirePerson[];
  institutional_exposure: InstitutionExposure[];
  exposure_score: number;
  retaliation_risk: RetaliationRisk;
  silver_lining: SilverLiningOpponent[];
  summary_en: string;
  summary_bn: string;
}

export interface AllianceGainItem {
  person: DecisionPersonInfo;
  tie_to_target: number;
  closeness_to_owner: number;
  influence_score: number;
  has_business_power_edge: boolean;
  gain_score: number;
  reason: string;
}

export interface AllianceLossItem {
  person: DecisionPersonInfo;
  target_conflict_person: DecisionPersonInfo;
  is_direct_target_conflict: boolean;
  conflict_strength: number;
  closeness_to_owner: number;
  loss_score: number;
  reason: string;
}

export interface AllianceSimulationResponse {
  is_estimate: boolean;
  generated_at: string;
  highlight_node_ids: string[];
  target: DecisionPersonInfo;
  gains: AllianceGainItem[];
  gain_sum: number;
  losses: AllianceLossItem[];
  loss_sum: number;
  net: number;
  net_normalized: number;
  net_label: string;
  summary_en: string;
  summary_bn: string;
}

export interface DebtorRiskItem {
  person: DecisionPersonInfo;
  amount_owed: number;
  overdue_amount: number;
  overdue_ratio: number;
  debts_owed_count: number;
  reliability_score: number;
  p_default: number;
  p_chain: number;
  chain_debtors: DecisionPersonInfo[];
  expected_loss: number;
  risk_label: 'low' | 'medium' | 'high';
  reason: string;
}

export interface PayableItem {
  note_id: string;
  person?: DecisionPersonInfo | null;
  institution_name?: string | null;
  amount: number;
  due_date?: string | null;
  days_left?: number | null;
  is_overdue: boolean;
  priority: string;
  body_snippet: string;
}

export interface FinancialRiskRadarResponse {
  is_estimate: boolean;
  generated_at: string;
  highlight_node_ids: string[];
  receivable_total: number;
  payable_total: number;
  overdue_receivable: number;
  total_expected_loss: number;
  debtors: DebtorRiskItem[];
  payables_due_soon: PayableItem[];
  summary_en: string;
  summary_bn: string;
}

export interface MediatorCandidate {
  rank: number;
  person: DecisionPersonInfo;
  score: number;
  closeness_to_owner: number;
  tie_to_target: number;
  tie_to_other?: number | null;
  influence_score: number;
  reliability_score: number;
  path_description: string;
  recommended_approach: string;
  reason: string;
}

export interface MediatorResponse {
  is_estimate: boolean;
  generated_at: string;
  highlight_node_ids: string[];
  mode: 'request' | 'mediate';
  target: DecisionPersonInfo;
  other?: DecisionPersonInfo | null;
  candidates: MediatorCandidate[];
  excluded_count: number;
  summary_en: string;
  summary_bn: string;
}

export const decisionApi = {
  simulateConflict: (targetId: string) =>
    apiFetch<ConflictSimulationResponse>('/api/v1/decision/conflict', {
      method: 'POST',
      body: JSON.stringify({ target_id: targetId }),
    }),
  simulateAlliance: (targetId: string) =>
    apiFetch<AllianceSimulationResponse>('/api/v1/decision/alliance', {
      method: 'POST',
      body: JSON.stringify({ target_id: targetId }),
    }),
  getFinancialRadar: () =>
    apiFetch<FinancialRiskRadarResponse>('/api/v1/decision/financial-radar'),
  findMediators: (mode: 'request' | 'mediate', targetId: string, otherId?: string) =>
    apiFetch<MediatorResponse>('/api/v1/decision/mediators', {
      method: 'POST',
      body: JSON.stringify({ mode, target_id: targetId, other_id: otherId || null }),
    }),
};



const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

let accessToken: string | null = typeof window !== 'undefined' ? sessionStorage.getItem('pg_access_token') : null;
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (token: string) => void;
  reject: (error: unknown) => void;
}> = [];

const processQueue = (error: unknown, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else if (token) {
      prom.resolve(token);
    }
  });
  failedQueue = [];
};

export const authStorage = {
  getAccessToken: () => accessToken || (typeof window !== 'undefined' ? sessionStorage.getItem('pg_access_token') : null),
  setAccessToken: (token: string | null) => {
    accessToken = token;
    if (typeof window !== 'undefined') {
      if (token) {
        sessionStorage.setItem('pg_access_token', token);
      } else {
        sessionStorage.removeItem('pg_access_token');
      }
    }
  },
  getRefreshToken: () => localStorage.getItem('pg_refresh_token'),
  setRefreshToken: (token: string | null) => {
    if (token) {
      localStorage.setItem('pg_refresh_token', token);
    } else {
      localStorage.removeItem('pg_refresh_token');
    }
  },
  clear: () => {
    accessToken = null;
    if (typeof window !== 'undefined') {
      sessionStorage.removeItem('pg_access_token');
    }
    localStorage.removeItem('pg_refresh_token');
    localStorage.removeItem('pg_user');
  },
  getUser: (): UserResponse | null => {
    const raw = localStorage.getItem('pg_user');
    if (!raw) return null;
    try {
      return JSON.parse(raw);
    } catch {
      return null;
    }
  },
  setUser: (user: UserResponse | null) => {
    if (user) {
      localStorage.setItem('pg_user', JSON.stringify(user));
    } else {
      localStorage.removeItem('pg_user');
    }
  },
};

export class ApiError extends Error {
  status: number;
  data: any;

  constructor(status: number, message: string, data?: any) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
  }
}

export async function apiFetch<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE_URL}${endpoint.startsWith('/') ? endpoint : `/${endpoint}`}`;
  const headers = new Headers(options.headers || {});

  if (!headers.has('Accept')) {
    headers.set('Accept', 'application/json');
  }

  const token = authStorage.getAccessToken();
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json');
  }

  let response: Response;
  try {
    response = await fetch(url, { ...options, headers });
  } catch (err: any) {
    throw new ApiError(0, err.message || 'Network error');
  }

  // Handle 401 Unauthorized with token refresh rotation
  if (response.status === 401 && !endpoint.includes('/auth/login') && !endpoint.includes('/auth/refresh')) {
    const refreshToken = authStorage.getRefreshToken();
    if (!refreshToken) {
      authStorage.clear();
      window.dispatchEvent(new CustomEvent('auth:unauthorized'));
      throw new ApiError(401, 'Unauthorized');
    }

    if (isRefreshing) {
      // Queue until refresh resolves
      try {
        const newToken = await new Promise<string>((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        });
        headers.set('Authorization', `Bearer ${newToken}`);
        const retryRes = await fetch(url, { ...options, headers });
        if (!retryRes.ok) {
          const errData = await retryRes.json().catch(() => null);
          throw new ApiError(retryRes.status, errData?.detail || retryRes.statusText, errData);
        }
        if (retryRes.status === 204) return undefined as unknown as T;
        return await retryRes.json();
      } catch (err) {
        throw err;
      }
    }

    isRefreshing = true;

    try {
      const refreshRes = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });

      if (!refreshRes.ok) {
        authStorage.clear();
        processQueue(new ApiError(401, 'Session expired'));
        window.dispatchEvent(new CustomEvent('auth:unauthorized'));
        throw new ApiError(401, 'Session expired');
      }

      const tokenData: TokenResponse = await refreshRes.json();
      authStorage.setAccessToken(tokenData.access_token);
      authStorage.setRefreshToken(tokenData.refresh_token);
      processQueue(null, tokenData.access_token);

      // Retry original request
      headers.set('Authorization', `Bearer ${tokenData.access_token}`);
      const retryRes = await fetch(url, { ...options, headers });
      if (!retryRes.ok) {
        const errData = await retryRes.json().catch(() => null);
        throw new ApiError(retryRes.status, errData?.detail || retryRes.statusText, errData);
      }
      if (retryRes.status === 204) return undefined as unknown as T;
      return await retryRes.json();
    } catch (refreshErr) {
      authStorage.clear();
      processQueue(refreshErr);
      window.dispatchEvent(new CustomEvent('auth:unauthorized'));
      throw refreshErr;
    } finally {
      isRefreshing = false;
    }
  }

  if (!response.ok) {
    let errorDetail = response.statusText;
    let errorData = null;
    try {
      errorData = await response.json();
      if (errorData?.detail) {
        errorDetail = typeof errorData.detail === 'string'
          ? errorData.detail
          : JSON.stringify(errorData.detail);
      }
    } catch {
      // not json
    }
    throw new ApiError(response.status, errorDetail, errorData);
  }

  if (response.status === 204) {
    return undefined as unknown as T;
  }

  return response.json();
}

export interface BackupRestoreResponse {
  status: string;
  mode: string;
  rows_restored: number;
  tables: Record<string, number>;
  restored_at: string;
}

export const backupApi = {
  exportBackup: async (password: string): Promise<Blob> => {
    const url = `${API_BASE_URL}/api/v1/backup/export`;
    const token = authStorage.getAccessToken();
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    const res = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify({ password }),
    });
    if (!res.ok) {
      let errorMsg = 'Failed to export backup';
      try {
        const errJson = await res.json();
        errorMsg = errJson.detail || errJson.message || errorMsg;
      } catch {
        // default
      }
      throw new Error(errorMsg);
    }
    return res.blob();
  },
  restoreBackup: async (formData: FormData): Promise<BackupRestoreResponse> => {
    return apiFetch<BackupRestoreResponse>('/api/v1/backup/restore', {
      method: 'POST',
      body: formData,
    });
  },
};

export interface ActivityLogItem {
  id: string;
  created_at: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  summary: string;
  request_id: string | null;
  meta: Record<string, unknown> | null;
}

export interface ActivityLogListResponse {
  items: ActivityLogItem[];
  total: number;
  limit: number;
  offset: number;
}

export const activityApi = {
  list: (params?: { entity_type?: string; action?: string; limit?: number; offset?: number }) => {
    const sp = new URLSearchParams();
    if (params?.entity_type) sp.set('entity_type', params.entity_type);
    if (params?.action) sp.set('action', params.action);
    if (params?.limit) sp.set('limit', String(params.limit));
    if (params?.offset) sp.set('offset', String(params.offset));
    const qs = sp.toString();
    return apiFetch<ActivityLogListResponse>(`/api/v1/activity-logs${qs ? `?${qs}` : ''}`);
  },
};

