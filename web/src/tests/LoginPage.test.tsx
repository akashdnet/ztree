import { screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { LoginPage } from '../pages/LoginPage';
import { renderWithProviders } from './testUtils';
import * as client from '../api/client';
import { useAuthStore } from '../stores/authStore';

describe('LoginPage Component', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    useAuthStore.setState({
      user: null,
      isAuthenticated: false,
      isLoading: false,
    });
  });

  it('renders login form inputs and submit button', () => {
    renderWithProviders(<LoginPage />);

    expect(screen.getByPlaceholderText('owner')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('••••••••••••')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sign In|প্রবেশ করুন/i })).toBeInTheDocument();
  });

  it('shows error banner when login credentials are invalid', async () => {
    vi.spyOn(client, 'apiFetch').mockRejectedValueOnce(
      new client.ApiError(401, 'invalid_credentials', 'Invalid username or password')
    );

    renderWithProviders(<LoginPage />);

    fireEvent.change(screen.getByPlaceholderText('owner'), {
      target: { value: 'wronguser' },
    });
    fireEvent.change(screen.getByPlaceholderText('••••••••••••'), {
      target: { value: 'wrongpassword' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Sign In|প্রবেশ করুন/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Invalid username or password|ভুল ইউজারনেম বা পাসওয়ার্ড/i)
      ).toBeInTheDocument();
    });
  });

  it('reveals 2FA input field when 2FA code is required', async () => {
    vi.spyOn(client, 'apiFetch').mockRejectedValueOnce(
      new client.ApiError(400, 'totp_required', '2FA code required')
    );

    renderWithProviders(<LoginPage />);

    fireEvent.change(screen.getByPlaceholderText('owner'), {
      target: { value: 'owner' },
    });
    fireEvent.change(screen.getByPlaceholderText('••••••••••••'), {
      target: { value: 'validpassword123' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Sign In|প্রবেশ করুন/i }));

    await waitFor(() => {
      expect(screen.getByPlaceholderText('123456')).toBeInTheDocument();
    });
  });

  it('submits successfully and updates authStore state', async () => {
    const mockUser: client.UserResponse = {
      id: '018f0000-0000-7000-8000-000000000001',
      username: 'owner',
      totp_enabled: false,
      created_at: new Date().toISOString(),
    };

    vi.spyOn(client, 'apiFetch').mockImplementation(async (url) => {
      if (url === '/api/v1/auth/login') {
        return {
          access_token: 'fake-access-token',
          refresh_token: 'fake-refresh-token',
          token_type: 'bearer',
        } as any;
      }
      if (url === '/api/v1/auth/me') {
        return mockUser as any;
      }
      return {} as any;
    });

    renderWithProviders(<LoginPage />);

    fireEvent.change(screen.getByPlaceholderText('owner'), {
      target: { value: 'owner' },
    });
    fireEvent.change(screen.getByPlaceholderText('••••••••••••'), {
      target: { value: 'correctpassword123' },
    });

    fireEvent.click(screen.getByRole('button', { name: /Sign In|প্রবেশ করুন/i }));

    await waitFor(() => {
      expect(useAuthStore.getState().isAuthenticated).toBe(true);
      expect(useAuthStore.getState().user?.username).toBe('owner');
    });
  });
});
