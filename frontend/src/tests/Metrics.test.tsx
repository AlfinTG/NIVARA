import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { axe } from 'jest-axe';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import type { CurrentUser, MetricItem, MetricsResponse } from '../api/types';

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
import * as clustersApi from '../api/clusters';
import * as metricsApi from '../api/metrics';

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

const mockAdmin: CurrentUser = {
  id: 'u-admin',
  email: 'admin@test.gov.in',
  role: 'admin',
  district_scope: null,
  department_scope: null,
  is_active: true,
};

const sampleMetrics: MetricItem[] = [
  {
    name: 'Classification agreement (rules, synthetic)',
    formula: 'correct / evaluated_clusters',
    data_window: 'Eval run on synthetic data',
    value: 0.7345,
    numerator: null,
    denominator: null,
    note: 'Clustering: tfidf.',
    synthetic: true,
  },
  {
    name: 'Review acceptance rate',
    formula: '(accepted + edited) / all reviews',
    data_window: 'All time (synthetic)',
    value: 0.8,
    numerator: 4,
    denominator: 5,
    note: null,
    synthetic: true,
  },
  {
    name: 'Repeat complaint rate',
    formula: 'is_repeat / total',
    data_window: 'All time (synthetic)',
    value: 0.4,
    numerator: 2,
    denominator: 5,
    note: null,
    synthetic: true,
  },
  {
    name: 'Action closure rate',
    formula: 'done / created',
    data_window: 'All time (synthetic)',
    value: 0.5,
    numerator: 1,
    denominator: 2,
    note: null,
    synthetic: true,
  },
  {
    name: 'Time to identify emerging issue',
    formula: 'mean days first_seen → first_alert',
    data_window: 'All time (synthetic)',
    value: 3.0,
    numerator: 1,
    denominator: null,
    note: 'Computed over 1 cluster.',
    synthetic: true,
  },
];

const mockMetricsResponse: MetricsResponse = {
  metrics: sampleMetrics,
  synthetic: true,
};

function renderMetrics(route: string = '/metrics', user: CurrentUser = mockAdmin) {
  sessionStorage.setItem('nivara_access_token', 'tok');
  vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(user);
  vi.mocked(clustersApi.listClusters).mockResolvedValue({
    items: [],
    total: 0,
    limit: 50,
    offset: 0,
  });
  return render(
    <MemoryRouter initialEntries={[route]}>
      <App />
    </MemoryRouter>,
  );
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  sessionStorage.clear();
});

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe('MetricsPage', () => {
  beforeEach(() => {
    vi.mocked(metricsApi.getMetrics).mockResolvedValue(mockMetricsResponse);
  });

  it('shows loading state initially', async () => {
    // Keep the promise pending for the loading check
    vi.mocked(metricsApi.getMetrics).mockReturnValue(new Promise(() => {}));
    renderMetrics();
    await waitFor(() => {
      expect(screen.getByRole('status')).toBeInTheDocument();
    });
  });

  it('renders metric names after load', async () => {
    renderMetrics();
    await waitFor(() => {
      expect(
        screen.getByText('Classification agreement (rules, synthetic)'),
      ).toBeInTheDocument();
    });
    expect(screen.getByText('Review acceptance rate')).toBeInTheDocument();
    expect(screen.getByText('Repeat complaint rate')).toBeInTheDocument();
    expect(screen.getByText('Action closure rate')).toBeInTheDocument();
    expect(screen.getByText('Time to identify emerging issue')).toBeInTheDocument();
  });

  it('renders th[scope=col] headers', async () => {
    renderMetrics();
    await waitFor(() => {
      expect(screen.getByText('Classification agreement (rules, synthetic)')).toBeInTheDocument();
    });
    const ths = document.querySelectorAll('th[scope="col"]');
    expect(ths.length).toBeGreaterThanOrEqual(4);
  });

  it('shows error state when API fails', async () => {
    vi.mocked(metricsApi.getMetrics).mockRejectedValue(new Error('Network error'));
    renderMetrics();
    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });
  });

  it('shows synthetic note', async () => {
    renderMetrics();
    await waitFor(() => {
      // Multiple elements contain "synthetic" — check the page-level note
      const notes = screen.getAllByText(/synthetic/i);
      expect(notes.length).toBeGreaterThan(0);
    });
  });

  it('shows rate with count note (4 / 5 for review acceptance)', async () => {
    renderMetrics();
    await waitFor(() => {
      expect(screen.getByText(/4 \/ 5/)).toBeInTheDocument();
    });
  });

  it('Metrics nav link visible to officer', async () => {
    vi.mocked(metricsApi.getMetrics).mockResolvedValue(mockMetricsResponse);
    renderMetrics('/overview', mockOfficer);
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Metrics' })).toBeInTheDocument();
    });
  });

  it('Metrics nav link visible to admin', async () => {
    renderMetrics('/overview');
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Metrics' })).toBeInTheDocument();
    });
  });

  it('passes axe accessibility check', async () => {
    const { container } = renderMetrics();
    await waitFor(() => {
      expect(screen.getByText('Classification agreement (rules, synthetic)')).toBeInTheDocument();
    });
    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });
});
