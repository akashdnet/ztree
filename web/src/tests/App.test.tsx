import { render, screen } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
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

describe('App Shell', () => {
  it('renders login page when unauthenticated', async () => {
    render(<App />);

    const heading = screen.getByRole('heading', { level: 2 });
    expect(heading).toHaveTextContent(/Personal Graph|পার্সোনাল গ্রাফ/i);
    expect(screen.getByRole('button', { name: /Sign In|প্রবেশ করুন/i })).toBeInTheDocument();
  });
});
