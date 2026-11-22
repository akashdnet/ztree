import { create } from 'zustand';
import { apiFetch, authStorage, type TokenResponse, type UserResponse } from '../api/client';

interface AuthState {
  user: UserResponse | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (username: string, password: string, totp?: string) => Promise<void>;
  logout: () => Promise<void>;
  checkAuth: () => Promise<void>;
  setUser: (user: UserResponse | null) => void;
}

export const useAuthStore = create<AuthState>((set) => {
  // Listen for 401 unauthorized events from client.ts
  if (typeof window !== 'undefined') {
    window.addEventListener('auth:unauthorized', () => {
      set({ user: null, isAuthenticated: false, isLoading: false });
    });
  }

  return {
    user: authStorage.getUser(),
    isAuthenticated: !!authStorage.getRefreshToken(),
    isLoading: true,

    login: async (username: string, password: string, totp?: string) => {
      const data = await apiFetch<TokenResponse>('/api/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          username,
          password,
          totp: totp?.trim() || null,
        }),
      });

      authStorage.setAccessToken(data.access_token);
      authStorage.setRefreshToken(data.refresh_token);

      const me = await apiFetch<UserResponse>('/api/v1/auth/me');
      authStorage.setUser(me);

      set({
        user: me,
        isAuthenticated: true,
        isLoading: false,
      });
    },

    logout: async () => {
      const refreshToken = authStorage.getRefreshToken();
      try {
        if (refreshToken) {
          await apiFetch('/api/v1/auth/logout', {
            method: 'POST',
            body: JSON.stringify({ refresh_token: refreshToken }),
          });
        }
      } catch {
        // Ignore logout errors
      } finally {
        authStorage.clear();
        set({ user: null, isAuthenticated: false, isLoading: false });
      }
    },

    checkAuth: async () => {
      const refreshToken = authStorage.getRefreshToken();
      if (!refreshToken) {
        set({ user: null, isAuthenticated: false, isLoading: false });
        return;
      }

      try {
        // Try refresh to get new access token
        const tokenData = await apiFetch<TokenResponse>('/api/v1/auth/refresh', {
          method: 'POST',
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        authStorage.setAccessToken(tokenData.access_token);
        authStorage.setRefreshToken(tokenData.refresh_token);

        const me = await apiFetch<UserResponse>('/api/v1/auth/me');
        authStorage.setUser(me);
        set({ user: me, isAuthenticated: true, isLoading: false });
      } catch {
        authStorage.clear();
        set({ user: null, isAuthenticated: false, isLoading: false });
      }
    },

    setUser: (user: UserResponse | null) => {
      authStorage.setUser(user);
      set({ user, isAuthenticated: !!user });
    },
  };
});
