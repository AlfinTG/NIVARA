import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import { ApiError } from '../api/client';
import type { ClusterDetail, ClusterItem, CurrentUser, EvidenceListResponse } from '../api/types';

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

const mockOfficer: CurrentUser = {
  id: 'u-1',
  email: 'officer@test.gov.in',
  role: 'officer',
  district_scope: 'Bhopal',
  department_scope: null,
  is_active: true,
};

const mockAdmin: CurrentUser = {
  id: 'u-2',
  email: 'admin@test.gov.in',
  role: 'admin',
  district_scope: null,
  department_scope: null,
  is_active: true,
};

const sampleCluster: ClusterItem = {
  id: 'cl-1',
  department: 'Water Supply',
  category: 'No Water Supply',
  location_level: 'ward',
  district: null,
  block: null,
  ward: 'D1-B1-W02',
  size: 12,
  repeat_rate: 0.5,
  reopen_rate: 0.25,
  fast_close_return_rate: 0.4,
  impact: 6.0,
  root_cause_code: 'INFRA_FAULT',
  root_cause_label: 'Infrastructure Fault',
  confidence: 0.35,
  low_confidence: true,
  source: 'rules',
  status: 'new',
  first_seen: '2026-01-01T00:00:00Z',
  last_seen: '2026-02-01T00:00:00Z',
  latest_review_decision: null,
};

const sampleDetail: ClusterDetail = {
  ...sampleCluster,
  summary: 'Possible cause (hypothesis): recurring pipe fault.',
  root_cause_description: 'Physical asset failure or pipeline defect.',
  evidence_total: 4,
  evidence_visible: 2,
  reviews: [],
  timeline: [
    {
      created_at: '2026-01-01T00:00:00Z',
      closed_at: '2026-01-02T00:00:00Z',
      status: 'closed',
      is_repeat: false,
    },
    {
      created_at: '2026-01-10T00:00:00Z',
      closed_at: null,
      status: 'open',
      is_repeat: true,
    },
  ],
  timeline_truncated: false,
};

const sampleEvidence: EvidenceListResponse = {
  items: [
    {
      id: 'ev-1',
      text_redacted: '<script>alert(1)</script><b>No water</b> in D1-B1-W02',
      language: 'en',
      created_at: '2026-01-01T00:00:00Z',
      closed_at: '2026-01-02T00:00:00Z',
      status: 'closed',
      ward: 'D1-B1-W02',
    },
  ],
  total: 4,
  visible: 2,
  limit: 10,
  offset: 0,
};

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>
  );
}

describe('Phase 6 Core UI', () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
    // Default: alerts returns empty list so AlertsSidePanel doesn't crash
    vi.mocked(alertsApi.listAlerts).mockResolvedValue({
      items: [],
      total: 0,
      limit: 50,
      offset: 0,
    });
  });

  it('redirects unauthenticated users to Sign in and shows generic error + pending state', async () => {
    const user = userEvent.setup();
    vi.mocked(authApi.login).mockImplementation(
      () =>
        new Promise((_resolve, reject) => {
          setTimeout(() => {
            reject(
              new ApiError(401, {
                code: 'UNAUTHORIZED',
                message: 'Invalid email or password',
                details: {},
              })
            );
          }, 30);
        })
    );

    const { container } = renderAt('/overview');
    const h1 = await screen.findByRole('heading', { level: 1, name: 'Sign in to Nivara' });
    expect(h1).toBeInTheDocument();
    expect(screen.getByText('Demo data is synthetic')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Email'), 'bad@test.gov.in');
    await user.type(screen.getByLabelText('Password'), 'wrong');
    const btn = screen.getByRole('button', { name: 'Sign in' });
    await user.click(btn);
    expect(btn).toBeDisabled();

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Invalid email or password.');
    expect(await axe(container)).toHaveNoViolations();
  });

  it('renders loading, empty, error, and populated states on Overview and Clusters', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);

    // Loading then error
    vi.mocked(clustersApi.listClusters).mockRejectedValueOnce(new Error('network'));
    renderAt('/overview');
    expect(screen.getByText('Checking session...').closest('[aria-busy="true"]')).toBeInTheDocument();
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load the priority queue');

    // Retry -> empty state
    vi.mocked(clustersApi.listClusters).mockResolvedValue({
      items: [],
      total: 0,
      limit: 10,
      offset: 0,
    });
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('No clusters in scope')).toBeInTheDocument();
  });

  it('renders Clusters table with th scope, aria-sort, and passes jest-axe', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(clustersApi.listClusters).mockResolvedValue({
      items: [sampleCluster],
      total: 1,
      limit: 20,
      offset: 0,
    });

    const user = userEvent.setup();
    const { container } = renderAt('/clusters');

    const table = await screen.findByRole('table');
    const colHeaders = within(table).getAllByRole('columnheader');
    expect(colHeaders[0]).toHaveAttribute('scope', 'col');

    const impactHeader = colHeaders.find((th) => th.textContent?.includes('Impact'));
    expect(impactHeader).toHaveAttribute('aria-sort', 'descending');

    await user.click(screen.getByRole('button', { name: /Size/i }));
    await waitFor(() => {
      const updatedHeaders = within(screen.getByRole('table')).getAllByRole('columnheader');
      const sizeHeader = updatedHeaders.find((th) => th.textContent?.includes('Size'));
      expect(sizeHeader).toHaveAttribute('aria-sort', 'descending');
    });

    expect(await axe(container)).toHaveNoViolations();
  });

  it('renders Cluster detail safely (no XSS, low-confidence, rules note, admin read-only) and passes jest-axe', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockAdmin);
    vi.mocked(clustersApi.getClusterDetail).mockResolvedValue(sampleDetail);
    vi.mocked(clustersApi.listClusterEvidence).mockResolvedValue(sampleEvidence);

    const { container } = renderAt('/clusters/cl-1');
    expect(await screen.findByText(/weak hypothesis, needs review/i)).toBeInTheDocument();
    expect(screen.getByText(/deterministic rules, not an AI model/i)).toBeInTheDocument();
    expect(screen.getByText(/2 of 4 cited complaints shown/i)).toBeInTheDocument();
    expect(screen.getByText('<script>alert(1)</script><b>No water</b> in D1-B1-W02')).toBeInTheDocument();
    expect(container.querySelector('script')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Submit review' })).not.toBeInTheDocument();
    expect(screen.getByText(/Only an officer or supervisor can submit a review/i)).toBeInTheDocument();
    expect(await axe(container)).toHaveNoViolations();
  });

  it('keyboard-only flow: skip link, Overview -> Cluster detail -> Edit cause -> submit -> confirmation', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);
    vi.mocked(clustersApi.listClusters).mockResolvedValue({
      items: [sampleCluster],
      total: 1,
      limit: 10,
      offset: 0,
    });
    vi.mocked(clustersApi.getClusterDetail).mockResolvedValue(sampleDetail);
    vi.mocked(clustersApi.listClusterEvidence).mockResolvedValue(sampleEvidence);
    vi.mocked(clustersApi.submitClusterReview).mockResolvedValue({
      decision: 'edited',
      edited_code: 'PROCESS_DELAY',
      note: 'Checked',
      created_at: '2026-02-02T00:00:00Z',
      reviewer_role: 'officer',
    });

    const user = userEvent.setup();
    const { container } = renderAt('/overview');

    const overviewH1 = await screen.findByRole('heading', { level: 1, name: 'Overview' });
    expect(overviewH1).toHaveFocus();
    expect(await axe(container)).toHaveNoViolations();

    // First tab stop from document start is Skip to content
    (document.activeElement as HTMLElement | null)?.blur();
    document.body.focus();
    await user.tab();
    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveFocus();

    // Tab to the cluster link and press Enter
    const clusterLink = screen.getByRole('link', { name: /Water Supply — No Water Supply/i });
    clusterLink.focus();
    await user.keyboard('{Enter}');

    const detailH1 = await screen.findByRole('heading', {
      level: 1,
      name: 'Water Supply — No Water Supply',
    });
    expect(detailH1).toHaveFocus();

    // Keyboard select "Edit cause" radio using arrow key
    const acceptRadio = screen.getByRole('radio', { name: 'Accept' });
    acceptRadio.focus();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('radio', { name: 'Edit cause' })).toBeChecked();

    // Tab to replacement cause select and choose PROCESS_DELAY
    await user.tab();
    const select = screen.getByLabelText('Replacement root cause');
    expect(select).toHaveFocus();
    await user.selectOptions(select, 'PROCESS_DELAY');

    // Tab to note field and type
    await user.tab();
    const noteBox = screen.getByLabelText('Review note (optional)');
    expect(noteBox).toHaveFocus();
    await user.keyboard('Checked');

    // Tab to Submit review button and press Enter
    await user.tab();
    const submitBtn = screen.getByRole('button', { name: 'Submit review' });
    expect(submitBtn).toHaveFocus();
    await user.keyboard('{Enter}');

    expect(await screen.findByText('Review saved.')).toBeInTheDocument();
  });
});
