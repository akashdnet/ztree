import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from '../App';
import '../i18n';

// Mock fetch
globalThis.fetch = vi.fn().mockImplementation(() =>
  Promise.resolve({
    ok: true,
    json: () =>
      Promise.resolve({
        status: 'ok',
        db: 'connected',
        version: '0.1.0',
      }),
  })
);

describe('App Component', () => {
  it('renders system status and title heading', async () => {
    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    const heading = screen.getByRole('heading', { level: 1 });
    expect(heading).toHaveTextContent(/Personal Graph|পার্সোনাল গ্রাফ/i);
    expect(screen.getByText(/System Status|সিস্টেম স্ট্যাটাস/i)).toBeInTheDocument();
  });
});
