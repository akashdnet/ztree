import type { components } from './schema';

export type Schemas = components['schemas'];
export type PersonResponse = Schemas['PersonResponse'];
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
