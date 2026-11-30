import { cleanup, render, screen } from '@testing-library/react';
import { axe } from 'jest-axe';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import type { AuditLogListResponse, CurrentUser } from '../api/types';

// ---------------------------------------------------------------------------
// Mock all API modules consumed anywhere in the component tree so that tests
// that only care about audit don't need to satisfy other routes.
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

vi.mock('../api/metrics', () => ({
  getMetrics: vi.fn(),
}));

vi.mock('../api/geo', () => ({
  getRepeatIntensity: vi.fn(),
}));

import * as authApi from '../api/auth';
import * as auditApi from '../api/audit';

// ---------------------------------------------------------------------------
// Fixtures
// ---------------------------------------------------------------------------

const mockAdmin: CurrentUser = {
  id: 'u-admin',
  email: 'admin@test.gov.in',
  role: 'admin',
  district_scope: null,
  department_scope: null,
  is_active: true,
};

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

const sampleAuditResponse: AuditLogListResponse = {
  items: [
    {
      id: 'aud-1',
      timestamp: '2026-03-01T10:00:00Z',
      actor_id: 'u-officer',
      action: 'review.submit',
      entity: 'cluster',
      entity_id: 'cl-1',
      input_hash: 'abcdef01',
      output_snapshot: { decision: 'accepted' },
    },
  ],
  total: 1,
  limit: 50,
  offset: 0,
};

const emptyAuditResponse: AuditLogListResponse = {
  items: [],
  total: 0,
  limit: 50,
  offset: 0,
};

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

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

describe('AuditLogPage', () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  it('shows no "Audit log" nav link for officer', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);

    renderAt('/overview');
    // Wait for the overview heading (auth resolved)
    await screen.findByRole('heading', { level: 1, name: 'Overview' });

    expect(screen.queryByRole('link', { name: 'Audit log' })).not.toBeInTheDocument();
  });

  it('shows no "Audit log" nav link for supervisor', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockSupervisor);

    renderAt('/overview');
    await screen.findByRole('heading', { level: 1, name: 'Overview' });

    expect(screen.queryByRole('link', { name: 'Audit log' })).not.toBeInTheDocument();
  });

  it('shows "Audit log" nav link for admin', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(auditApi.listAuditLogs).mockResolvedValue(emptyAuditResponse);

    renderAt('/audit');
    await screen.findByRole('heading', { level: 1, name: 'Audit log' });

    expect(screen.getByRole('link', { name: 'Audit log' })).toBeInTheDocument();
  });

  it('shows no-permission page when officer navigates to /audit', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);

    renderAt('/audit');
    // RequireAuth should render "No permission"
    const h1 = await screen.findByRole('heading', { level: 1, name: 'No permission' });
    expect(h1).toBeInTheDocument();
    // listAuditLogs must NOT have been called
    expect(vi.mocked(auditApi.listAuditLogs)).not.toHaveBeenCalled();
  });

  it('shows loading state', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    // Never resolve
    vi.mocked(auditApi.listAuditLogs).mockReturnValue(new Promise(() => {}));

    renderAt('/audit');
    await screen.findByRole('heading', { level: 1, name: 'Audit log' });
    expect(await screen.findByText('Loading audit log…')).toBeInTheDocument();
  });

  it('shows error state', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(auditApi.listAuditLogs).mockRejectedValue(new Error('Server unavailable'));

    renderAt('/audit');
    await screen.findByRole('heading', { level: 1, name: 'Audit log' });
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Server unavailable');
  });

  it('shows empty state', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(auditApi.listAuditLogs).mockResolvedValue(emptyAuditResponse);

    renderAt('/audit');
    await screen.findByRole('heading', { level: 1, name: 'Audit log' });
    expect(
      await screen.findByText('No audit log entries match the current filters.')
    ).toBeInTheDocument();
  });

  it('renders populated table with th[scope=col] and passes axe', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(auditApi.listAuditLogs).mockResolvedValue(sampleAuditResponse);

    const { container } = renderAt('/audit');
    await screen.findByRole('heading', { level: 1, name: 'Audit log' });

    const table = await screen.findByRole('table', { name: 'Audit log entries' });
    expect(table).toBeInTheDocument();

    // All column headers must have scope="col"
    const ths = table.querySelectorAll('th');
    for (const th of Array.from(ths)) {
      expect(th).toHaveAttribute('scope', 'col');
    }

    // Data renders
    expect(screen.getByText('review.submit')).toBeInTheDocument();
    expect(screen.getByText('cluster')).toBeInTheDocument();

    expect(await axe(container)).toHaveNoViolations();
  });

  it('renders labeled filter inputs', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(auditApi.listAuditLogs).mockResolvedValue(emptyAuditResponse);

    renderAt('/audit');
    await screen.findByRole('heading', { level: 1, name: 'Audit log' });

    expect(screen.getByLabelText('Entity')).toBeInTheDocument();
    expect(screen.getByLabelText('Entity ID')).toBeInTheDocument();
    expect(screen.getByLabelText('Action')).toBeInTheDocument();
    expect(screen.getByLabelText('Actor ID')).toBeInTheDocument();
    expect(screen.getByLabelText('From')).toBeInTheDocument();
    expect(screen.getByLabelText('To')).toBeInTheDocument();
  });

  it('shows the synthetic-data banner', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(auditApi.listAuditLogs).mockResolvedValue(emptyAuditResponse);

    renderAt('/audit');
    await screen.findByRole('heading', { level: 1, name: 'Audit log' });

    expect(screen.getAllByText('Demo data is synthetic').length).toBeGreaterThanOrEqual(1);
  });
});
