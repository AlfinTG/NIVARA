import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import type { CurrentUser, GeoCell, GeoRepeatIntensityResponse } from '../api/types';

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
import * as geoApi from '../api/geo';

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

const sampleCells: GeoCell[] = [
  {
    district: 'Bhopal',
    block: 'Block-A',
    ward: 'W-01',
    complaint_count: 10,
    repeat_count: 6,
    repeat_rate: 0.6,
  },
  {
    district: 'Bhopal',
    block: 'Block-A',
    ward: 'W-02',
    complaint_count: 4,
    repeat_count: 1,
    repeat_rate: 0.25,
  },
  {
    district: 'Indore',
    block: 'Block-B',
    ward: 'W-10',
    complaint_count: 2,
    repeat_count: 0,
    repeat_rate: 0.0,
  },
];

const mockGeoResponse: GeoRepeatIntensityResponse = {
  cells: sampleCells,
  total_cells: sampleCells.length,
  synthetic: true,
};

const emptyGeoResponse: GeoRepeatIntensityResponse = {
  cells: [],
  total_cells: 0,
  synthetic: true,
};

function renderMap(route = '/map', user: CurrentUser = mockAdmin) {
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

describe('MapPage', () => {
  beforeEach(() => {
    vi.mocked(geoApi.getRepeatIntensity).mockResolvedValue(mockGeoResponse);
  });

  it('shows loading state initially', async () => {
    vi.mocked(geoApi.getRepeatIntensity).mockReturnValue(new Promise(() => {}));
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('status')).toBeInTheDocument();
    });
  });

  it('shows error state when API fails', async () => {
    vi.mocked(geoApi.getRepeatIntensity).mockRejectedValue(new Error('Network'));
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('alert')).toBeInTheDocument();
    });
  });

  it('shows empty state when no cells', async () => {
    vi.mocked(geoApi.getRepeatIntensity).mockResolvedValue(emptyGeoResponse);
    renderMap();
    await waitFor(() => {
      expect(screen.getByText(/no area data/i)).toBeInTheDocument();
    });
  });

  it('renders district headings', async () => {
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Bhopal' })).toBeInTheDocument();
      expect(screen.getByRole('heading', { name: 'Indore' })).toBeInTheDocument();
    });
  });

  it('renders data table with th[scope=col]', async () => {
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Bhopal' })).toBeInTheDocument();
    });
    const ths = document.querySelectorAll('th[scope="col"]');
    expect(ths.length).toBeGreaterThanOrEqual(5);
  });

  it('grid data equals table data (complaint counts match)', async () => {
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Bhopal' })).toBeInTheDocument();
    });
    // Grid cells show complaint_count in aria-label
    const btn = screen.getByRole('button', {
      name: /W-01.*10 complaints/i,
    });
    expect(btn).toBeInTheDocument();
    // Table also shows "10"
    const cells = screen.getAllByText('10');
    expect(cells.length).toBeGreaterThanOrEqual(1);
  });

  it('small-count areas (count=1) are included, not filtered out', async () => {
    const tinyCell: GeoCell = {
      district: 'Rewa',
      block: null,
      ward: null,
      complaint_count: 1,
      repeat_count: 0,
      repeat_rate: 0,
    };
    vi.mocked(geoApi.getRepeatIntensity).mockResolvedValue({
      cells: [tinyCell],
      total_cells: 1,
      synthetic: true,
    });
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Rewa' })).toBeInTheDocument();
    });
    // complaint_count=1 appears in both grid cell and table — just check it's present
    const ones = screen.getAllByText('1');
    expect(ones.length).toBeGreaterThanOrEqual(1);
  });

  it('shows Map nav link for officer', async () => {
    renderMap('/overview', mockOfficer);
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Map' })).toBeInTheDocument();
    });
  });

  it('shows Map nav link for admin', async () => {
    renderMap('/overview');
    await waitFor(() => {
      expect(screen.getByRole('link', { name: 'Map' })).toBeInTheDocument();
    });
  });

  it('selecting a grid cell filters the table and sets aria-pressed', async () => {
    const user = userEvent.setup();
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Bhopal' })).toBeInTheDocument();
    });
    // Before selection, all 3 rows in table
    expect(screen.getAllByRole('row').length).toBe(sampleCells.length + 1); // +1 for header

    // Click the W-01 cell using its accessible name
    const btn = screen.getByRole('button', {
      name: 'Ward W-01, 60 percent repeat rate, High, 10 complaints',
    });
    expect(btn).toHaveAttribute('aria-pressed', 'false');
    await user.click(btn);
    expect(btn).toHaveAttribute('aria-pressed', 'true');

    // After selection, only 1 data row
    await waitFor(() => {
      expect(screen.getAllByRole('row').length).toBe(2); // header + 1
    });
  });

  it('renders block rows, tile text lines, legend list, and sortable table', async () => {
    const user = userEvent.setup();
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Block Block-A' })).toBeInTheDocument();
    });
    expect(screen.getByRole('heading', { name: 'Block Block-B' })).toBeInTheDocument();

    // Tile lines: ward code, percentage, intensity, complaint count
    expect(screen.getByText('10 complaints')).toBeInTheDocument();
    expect(screen.getByText('4 complaints')).toBeInTheDocument();

    // Legend list
    const legend = screen.getByRole('list', { name: 'Repeat intensity legend' });
    expect(legend).toHaveTextContent('Low (<25%)');
    expect(legend).toHaveTextContent('Medium (25–49%)');
    expect(legend).toHaveTextContent('High (≥50%)');
    expect(legend).toHaveTextContent('No data');

    // Sortable table header
    const districtSortBtn = screen.getByRole('button', { name: 'District' });
    await user.click(districtSortBtn);
    expect(districtSortBtn.closest('th')).toHaveAttribute('aria-sort', 'ascending');
  });

  it('shows partial data notice when repeat_rate is null', async () => {
    vi.mocked(geoApi.getRepeatIntensity).mockResolvedValue({
      cells: [
        {
          district: 'Bhopal',
          block: 'D1-B1',
          ward: 'D1-B1-W01',
          complaint_count: 3,
          repeat_count: 0,
          repeat_rate: null,
        },
      ],
      total_cells: 1,
      synthetic: true,
    });
    renderMap();
    await waitFor(() => {
      expect(screen.getByRole('note')).toHaveTextContent(/partial data/i);
    });
    expect(
      screen.getByRole('button', {
        name: 'Ward D1-B1-W01, No data repeat rate, No data, 3 complaints',
      })
    ).toBeInTheDocument();
  });

  it('shows synthetic note', async () => {
    renderMap();
    await waitFor(() => {
      const notes = screen.getAllByText(/synthetic/i);
      expect(notes.length).toBeGreaterThan(0);
    });
  });

  it('passes axe accessibility check', async () => {
    const { container } = renderMap();
    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Bhopal' })).toBeInTheDocument();
    });
    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });
});
