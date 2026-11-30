import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe } from 'jest-axe';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';
import type {
  ClusterDetail,
  CurrentUser,
  EvidenceListResponse,
  InterventionItem,
  SuggestedActionsResponse,
} from '../api/types';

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

import * as authApi from '../api/auth';
import * as clustersApi from '../api/clusters';
import * as interventionsApi from '../api/interventions';

const mockOfficer: CurrentUser = {
  id: 'u-1',
  email: 'officer@test.gov.in',
  role: 'officer',
  district_scope: 'Bhopal',
  department_scope: null,
  is_active: true,
};

const mockSupervisor: CurrentUser = {
  id: 'u-2',
  email: 'supervisor@test.gov.in',
  role: 'supervisor',
  district_scope: null,
  department_scope: 'dept-1',
  is_active: true,
};

const sampleDetail: ClusterDetail = {
  id: 'cl-1',
  department: 'Water Supply',
  category: 'No Water Supply',
  location_level: 'ward',
  district: null,
  block: null,
  ward: 'D1-B1-W02',
  size: 10,
  repeat_rate: 0.5,
  reopen_rate: 0.1,
  fast_close_return_rate: 0.2,
  impact: 5.0,
  root_cause_code: 'INFRA_FAULT',
  root_cause_label: 'Infrastructure Fault',
  confidence: 0.7,
  low_confidence: false,
  source: 'rules',
  status: 'new',
  first_seen: '2026-01-01T00:00:00Z',
  last_seen: '2026-02-01T00:00:00Z',
  latest_review_decision: null,
  summary: 'Possible cause (hypothesis): broken line.',
  root_cause_description: 'Physical asset fault.',
  evidence_total: 1,
  evidence_visible: 1,
  reviews: [],
  timeline: [],
  timeline_truncated: false,
};

const emptyEvidence: EvidenceListResponse = {
  items: [],
  total: 0,
  visible: 0,
  limit: 10,
  offset: 0,
};

const sampleSuggestions: SuggestedActionsResponse = {
  cluster_id: 'cl-1',
  effective_root_cause_code: 'INFRA_FAULT',
  cause_origin: 'ai_hypothesis',
  templates: [
    {
      template_id: 'INFRA_1',
      action_text: 'Inspect fault site <script>alert(1)</script>',
      owner_role: 'Junior Engineer',
      suggested_due_days: 7,
    },
  ],
};

const sampleProposed: InterventionItem = {
  id: 'int-1',
  cluster_id: 'cl-1',
  cluster_label: 'Water Supply — No Water Supply (ward: D1-B1-W02)',
  action_text: 'Inspect fault site <script>alert(1)</script>',
  owner_role: 'Junior Engineer',
  status: 'proposed',
  due_date: '2026-12-10',
  created_at: '2026-11-30T10:00:00Z',
  closed_at: null,
  baseline_repeat_rate: 0.5,
  baseline_window_count: 6,
  post_repeat_rate: null,
  post_window_count: null,
  measurement_note: 'baseline_only_pending_data',
  creator_role: 'supervisor',
};

const sampleDone: InterventionItem = {
  ...sampleProposed,
  id: 'int-2',
  status: 'done',
  closed_at: '2026-08-09T18:00:00Z',
  post_repeat_rate: 0.2,
  post_window_count: 5,
  measurement_note: 'measured',
};

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>
  );
}

describe('Phase 7 Interventions UI', () => {
  beforeEach(() => {
    sessionStorage.clear();
    vi.clearAllMocks();
  });

  it('board renders loading, error, empty, and populated states with role-filtered buttons and XSS safety', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockOfficer);

    // Loading -> error
    vi.mocked(interventionsApi.listInterventions).mockRejectedValueOnce(new Error('fail'));
    renderAt('/interventions');
    expect(screen.getByText('Checking session...').closest('[aria-busy="true"]')).toBeInTheDocument();
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not load interventions');

    // Retry -> empty
    vi.mocked(interventionsApi.listInterventions).mockResolvedValueOnce({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    });
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText('No interventions yet')).toBeInTheDocument();

    // Populated as officer: proposed card has Drop but NOT Accept; Done card shows counts + association note
    cleanup();
    vi.mocked(interventionsApi.listInterventions).mockResolvedValueOnce({
      items: [sampleProposed, sampleDone],
      total: 2,
      limit: 100,
      offset: 0,
    });
    const { container } = renderAt('/interventions');
    expect(await screen.findByText(/No after value yet: the follow-up window is not covered by the data/i)).toBeInTheDocument();
    expect(screen.getByText(/This shows association, not proof that the action caused the change/i)).toBeInTheDocument();
    expect(screen.getByText(/Post repeat rate: 20% \(n=5\)/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Accept' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Drop' })).toBeInTheDocument();
    expect(container.querySelector('script')).toBeNull();
    expect(await axe(container)).toHaveNoViolations();
  });

  it('keyboard-only flow: Cluster detail -> use template -> edit -> submit -> board -> Accept', async () => {
    sessionStorage.setItem('nivara_access_token', 'tok');
    vi.mocked(authApi.fetchCurrentUser).mockResolvedValue(mockSupervisor);
    vi.mocked(clustersApi.getClusterDetail).mockResolvedValue(sampleDetail);
    vi.mocked(clustersApi.listClusterEvidence).mockResolvedValue(emptyEvidence);
    vi.mocked(interventionsApi.getSuggestedActions).mockResolvedValue(sampleSuggestions);
    vi.mocked(interventionsApi.listInterventions)
      .mockResolvedValueOnce({ items: [], total: 0, limit: 50, offset: 0 }) // on detail
      .mockResolvedValueOnce({ items: [sampleProposed], total: 1, limit: 100, offset: 0 }); // on board
    vi.mocked(interventionsApi.createIntervention).mockResolvedValue(sampleProposed);
    vi.mocked(interventionsApi.updateInterventionStatus).mockResolvedValue({
      ...sampleProposed,
      status: 'accepted',
    });

    const user = userEvent.setup();
    const { container } = renderAt('/clusters/cl-1');

    const useBtn = await screen.findByRole('button', { name: 'Use this template' });
    useBtn.focus();
    await user.keyboard('{Enter}');

    const actionField = await screen.findByLabelText('Action text');
    expect(await axe(container)).toHaveNoViolations();
    actionField.focus();
    await user.keyboard(' and log check');

    const createBtn = screen.getByRole('button', { name: 'Create intervention' });
    createBtn.focus();
    await user.keyboard('{Enter}');

    expect(await screen.findByText('Intervention created as proposed.')).toBeInTheDocument();

    // Navigate to Interventions board via left nav link with keyboard
    const navLink = screen.getByRole('link', { name: 'Interventions' });
    navLink.focus();
    await user.keyboard('{Enter}');

    const acceptBtn = await screen.findByRole('button', { name: 'Accept' });
    acceptBtn.focus();
    await user.keyboard('{Enter}');

    expect(await screen.findByText('Intervention moved to accepted.')).toBeInTheDocument();
  });
});
