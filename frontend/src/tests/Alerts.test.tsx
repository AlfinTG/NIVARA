import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import type { AlertItem, AlertListResponse, CurrentUser } from '../api/types';

// ---------------------------------------------------------------------------
// Mocks
// ---------------------------------------------------------------------------

vi.mock('../api/auth', () => ({
  login: vi.fn(),
  fetchCurrentUser: vi.fn(),
}));

vi.mock('../api/clusters', () => ({
  listClusters: vi.fn(),
  getClusterDetail: vi.fn(),
  listClusterEvidence: vi.fn(),
  submitClusterReview: vi.fn(),
}));

vi.mock('../api/interventions', () => ({
  getSuggestedActions: vi.fn(),
  createIntervention: vi.fn(),
  listInterventions: vi.fn(),
  updateInterventionStatus: vi.fn(),
}));

vi.mock('../api/audit', () => ({
  listAuditLogs: vi.fn(),
}));

vi.mock('../api/alerts', () => ({
  listAlerts: vi.fn(),
  acknowledgeAlert: vi.fn(),
}));

vi.mock('../api/metrics', () => ({
  getMetrics: vi.fn(),
}));

vi.mock('../api/geo', () => ({
  getRepeatIntensity: vi.fn(),
}));

import * as authApi from '../api/auth';
import * as alertsApi from '../api/alerts';
import * as clustersApi from '../api/clusters';

// ---------------------------------------------------------------------------
// Fixtures
// ---------------------------------------------------------------------------

const mockOfficer: CurrentUser = {
  id: 'u-officer',
  email: 'officer@test.gov.in',
  role: 'officer',
  district_scope: 'Bhopal',
  department_scope: null,
  is_active: true,
};

const mockSupervisor: CurrentUser = {
  id: 'u-supervisor',
  email: 'supervisor@test.gov.in',
  role: 'supervisor',
  district_scope: null,
  department_scope: 'dept-1',
  is_active: true,
};

const mockAdmin: CurrentUser = {
  id: 'u-admin',
  email: 'admin@test.gov.in',
  role: 'admin',
  district_scope: null,
  department_scope: null,
  is_active: true,
};

const sampleAlert: AlertItem = {
  id: 'a-1',
  cluster_id: 'cl-1',
  type: 'repeat_surge',
  severity: 'medium',
  created_at: '2026-03-01T10:00:00Z',
  acknowledged: false,
};

const emptyAlerts: AlertListResponse = {
  items: [],
  total: 0,
  limit: 50,
  offset: 0,
};

const populatedAlerts: AlertListResponse = {
  items: [sampleAlert],
  total: 1,
  limit: 50,
  offset: 0,
};

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>
  );
}

afterEach(() => {
  cleanup();
});

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe('AlertsPage', () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  it('shows Alerts nav link for officer', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(emptyAlerts);

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    expect(screen.getByRole('link', { name: 'Alerts' })).toBeInTheDocument();
  });

  it('shows Alerts nav link for supervisor', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockSupervisor);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(emptyAlerts);

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    expect(screen.getByRole('link', { name: 'Alerts' })).toBeInTheDocument();
  });

  it('shows loading state', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(alertsApi.listAlerts).mockReturnValue(new Promise(() => {}));

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    expect(await screen.findByText('Loading alerts…')).toBeInTheDocument();
  });

  it('shows error state', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(alertsApi.listAlerts).mockRejectedValue(new Error('Network error'));

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Network error');
  });

  it('shows empty state', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(emptyAlerts);

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    expect(await screen.findByText('No alerts in your scope.')).toBeInTheDocument();
  });

  it('renders populated table with th[scope=col] and passes axe', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(populatedAlerts);

    const { container } = renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });

    const table = await screen.findByRole('table', { name: 'Alerts' });
    const ths = Array.from(table.querySelectorAll('th'));
    for (const th of ths) {
      expect(th).toHaveAttribute('scope', 'col');
    }
    expect(screen.getByText('Repeat surge')).toBeInTheDocument();

    await waitFor(async () => {
      expect(await axe(container)).toHaveNoViolations();
    });
  });

  it('shows Acknowledge button for officer on unacknowledged alert', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(populatedAlerts);

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    expect(await screen.findByRole('button', { name: /acknowledge/i })).toBeInTheDocument();
  });

  it('admin sees no Acknowledge button', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(populatedAlerts);

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    await screen.findByRole('table', { name: 'Alerts' });
    expect(screen.queryByRole('button', { name: /acknowledge/i })).not.toBeInTheDocument();
  });

  it('clicking Acknowledge updates the row to Acknowledged', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(populatedAlerts);
    vi.mocked(alertsApi.acknowledgeAlert).mockResolvedValue({
      id: 'a-1',
      acknowledged: true,
      already_acknowledged: false,
    });

    const user = userEvent.setup();
    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    const btn = await screen.findByRole('button', { name: /acknowledge/i });
    await user.click(btn);

    await waitFor(() => {
      expect(screen.getByText('Acknowledged')).toBeInTheDocument();
    });
    expect(vi.mocked(alertsApi.acknowledgeAlert)).toHaveBeenCalledWith('a-1');
  });

  it('supervisor sees limitation notice', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockSupervisor);
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(emptyAlerts);

    renderAt('/alerts');
    await screen.findByRole('heading', { level: 1, name: 'Alerts' });
    expect(
      await screen.findByText(/supervisor view shows all alerts across departments/i)
    ).toBeInTheDocument();
  });
});

describe('AlertsSidePanel on Overview', () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  it('shows Recent alerts section on Overview', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(clustersApi.listClusters).mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(emptyAlerts);

    renderAt('/overview');
    await screen.findByRole('heading', { level: 1, name: 'Overview' });
    expect(
      await screen.findByRole('heading', { level: 2, name: /recent alerts/i })
    ).toBeInTheDocument();
  });

  it('side panel shows unacknowledged count in heading', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(clustersApi.listClusters).mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    vi.mocked(alertsApi.listAlerts).mockResolvedValue(populatedAlerts);

    renderAt('/overview');
    await screen.findByRole('heading', { level: 1, name: 'Overview' });
    // Heading shows (1 unacknowledged)
    const heading = await screen.findByRole('heading', {
      level: 2,
      name: /recent alerts \(1 unacknowledged\)/i,
    });
    expect(heading).toBeInTheDocument();
  });
});
