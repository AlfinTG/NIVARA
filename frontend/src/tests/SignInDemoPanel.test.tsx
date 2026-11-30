import { cleanup, render, screen, waitFor } from '@testing-library/react';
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
import type { CurrentUser } from '../api/types';

const officer: CurrentUser = {
  id: 'officer-1',
  email: 'officer@nivara.gov.in',
  role: 'officer',
  district_scope: 'Bhopal',
  department_scope: null,
  is_active: true,
};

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

  it('hides the demo accounts panel when the flag is unset or false', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', undefined);
    const { unmount } = renderSignIn();
    await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });
    expect(screen.queryByRole('region', { name: 'Synthetic demo accounts' })).not.toBeInTheDocument();
    unmount();

    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'false');

    const { container } = renderSignIn();
    await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });

    expect(screen.queryByRole('region', { name: 'Synthetic demo accounts' })).not.toBeInTheDocument();
    expect(screen.queryByText('officer@nivara.gov.in')).not.toBeInTheDocument();
    expect(await axe(container)).toHaveNoViolations();
  });

  it('disables demo sign-in when VITE_DEMO_PASSWORD is missing', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'true');
    vi.stubEnv('VITE_DEMO_PASSWORD', '');

    const { container } = renderSignIn();
    await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });

    const region = screen.getByRole('region', { name: 'Synthetic demo accounts' });
    expect(region).toBeInTheDocument();
    expect(region).toHaveTextContent('These demo accounts use synthetic data only.');
    expect(screen.getByText('officer@nivara.gov.in')).toBeInTheDocument();
    expect(screen.getByText('supervisor@nivara.gov.in')).toBeInTheDocument();
    expect(screen.getByText('admin@nivara.gov.in')).toBeInTheDocument();
    expect(screen.getByText(/demo password is not configured/i)).toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: /sign in as/i })).toHaveLength(3);
    for (const button of screen.getAllByRole('button', { name: /sign in as/i })) {
      expect(button).toBeDisabled();
    }
    expect(await axe(container)).toHaveNoViolations();
  });

  it('signs in as Officer through the normal auth path and passes jest-axe', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'true');
    vi.stubEnv('VITE_DEMO_PASSWORD', 'demo-pass-123');
    vi.mocked(authApi.login).mockResolvedValue({
      access_token: 'test-token',
      token_type: 'bearer',
      expires_in: 900,
    });
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(officer);

    const user = userEvent.setup();
    const { container } = renderSignIn();
    await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });

    await user.click(screen.getByRole('button', { name: 'Sign in as Officer' }));
    expect(authApi.login).toHaveBeenCalledTimes(1);
    expect(authApi.login).toHaveBeenCalledWith('officer@nivara.gov.in', 'demo-pass-123');
    expect(await screen.findByRole('heading', { level: 1, name: 'Overview' })).toBeInTheDocument();
    expect(await axe(container)).toHaveNoViolations();
  });

  it('disables every demo button while signing in and shows the normal error on failure', async () => {
    vi.stubEnv('VITE_SHOW_DEMO_ACCOUNTS', 'true');
    vi.stubEnv('VITE_DEMO_PASSWORD', 'demo-pass-123');
    let rejectLogin: (reason: Error) => void;
    vi.mocked(authApi.login).mockImplementation(
      () =>
        new Promise((_, reject) => {
          rejectLogin = reject;
        })
    );

    const user = userEvent.setup();
    renderSignIn();
    const panel = await screen.findByRole('region', { name: 'Synthetic demo accounts' });

    await user.click(screen.getByRole('button', { name: 'Sign in as Officer' }));
    expect(panel).toHaveAttribute('aria-busy', 'true');
    for (const button of screen.getAllByRole('button', { name: /sign in as/i })) {
      expect(button).toBeDisabled();
    }

    rejectLogin!(new Error('sign-in failed'));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.');
    await waitFor(() => expect(panel).toHaveAttribute('aria-busy', 'false'));
  });
});
