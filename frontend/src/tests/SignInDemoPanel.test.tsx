import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';

vi.mock('../api/auth', () => ({
  login: vi.fn(),
  fetchCurrentUser: vi.fn(),
}));

import * as authApi from '../api/auth';

function renderSignIn() {
  return render(
    <MemoryRouter initialEntries={['/signin']}>
      <App />
    </MemoryRouter>
  );
}

describe('Sign-in Demo accounts panel', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    cleanup();
  });

  it('hides the Demo accounts panel when VITE_SHOW_DEMO_ACCOUNTS is off', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'false');
    vi.stubEnv('VITE_DEMO_PASSWORD', 'demo-pass-123');

    const { container } = renderSignIn();
    await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });

    expect(screen.queryByRole('region', { name: 'Demo accounts' })).not.toBeInTheDocument();
    expect(screen.queryByText('officer@nivara.gov.in')).not.toBeInTheDocument();
    expect(await axe(container)).toHaveNoViolations();
  });

  it('shows emails and roles without password when VITE_DEMO_PASSWORD is empty', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'true');
    vi.stubEnv('VITE_DEMO_PASSWORD', '');

    const { container } = renderSignIn();
    await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });

    const region = screen.getByRole('region', { name: 'Demo accounts' });
    expect(region).toBeInTheDocument();
    expect(region).toHaveTextContent('Demo accounts for reviewers. All data is synthetic.');
    expect(screen.getByText('officer@nivara.gov.in')).toBeInTheDocument();
    expect(screen.getByText('supervisor@nivara.gov.in')).toBeInTheDocument();
    expect(screen.getByText('admin@nivara.gov.in')).toBeInTheDocument();
    expect(screen.queryByText(/Shared demo password/i)).not.toBeInTheDocument();
    expect(await axe(container)).toHaveNoViolations();
  });

  it('fills email and password for each role without auto-submitting and passes jest-axe', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'true');
    vi.stubEnv('VITE_DEMO_PASSWORD', 'demo-pass-123');

    const user = userEvent.setup();
    const { container } = renderSignIn();
    await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });

    expect(screen.getByText('demo-pass-123')).toBeInTheDocument();

    const emailInput = screen.getByLabelText('Email') as HTMLInputElement;
    const passwordInput = screen.getByLabelText('Password') as HTMLInputElement;

    await user.click(screen.getByRole('button', { name: /Fill sign-in form \(officer\)/i }));
    expect(emailInput.value).toBe('officer@nivara.gov.in');
    expect(passwordInput.value).toBe('demo-pass-123');

    await user.click(screen.getByRole('button', { name: /Fill sign-in form \(supervisor\)/i }));
    expect(emailInput.value).toBe('supervisor@nivara.gov.in');
    expect(passwordInput.value).toBe('demo-pass-123');

    await user.click(screen.getByRole('button', { name: /Fill sign-in form \(admin\)/i }));
    expect(emailInput.value).toBe('admin@nivara.gov.in');
    expect(passwordInput.value).toBe('demo-pass-123');

    expect(authApi.login).not.toHaveBeenCalled();
    expect(await axe(container)).toHaveNoViolations();
  });
});
