/**
 * Hand-written TypeScript types mirroring backend Pydantic schemas.
 * Known risk: schema drift between backend Pydantic models and these interfaces.
 */

export type UserRole = 'officer' | 'supervisor' | 'admin';

export interface CurrentUser {
  id: string;
  email: string;
  role: UserRole;
  district_scope: string | null;
  department_scope: string | null;
  is_active: boolean;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

export interface StandardErrorBody {
  code: string;
  message: string;
  details: Record<string, unknown> | unknown[];
}

export type ClusterStatus = 'new' | 'reviewed' | 'actioned' | 'resolved';
export type LocationLevel = 'ward' | 'block' | 'district';
export type ReviewDecision = 'accepted' | 'edited' | 'rejected';

export type RootCauseCode =
  | 'STAFF_SHORTAGE'
  | 'PROCESS_DELAY'
  | 'INFRA_FAULT'
  | 'RULE_CONFUSION'
  | 'POOR_COMMUNICATION'
  | 'HANDOFF_LOOP'
  | 'FIELD_VERIFICATION_GAP'
  | 'MATERIAL_SUPPLY_GAP'
  | 'OTHER_UNCLEAR';

export const ROOT_CAUSE_LABELS: Record<RootCauseCode, string> = {
  STAFF_SHORTAGE: 'Staff Shortage',
  PROCESS_DELAY: 'Process Delay',
  INFRA_FAULT: 'Infrastructure Fault',
  RULE_CONFUSION: 'Rule Confusion',
  POOR_COMMUNICATION: 'Poor Communication',
  HANDOFF_LOOP: 'Handoff Loop',
  FIELD_VERIFICATION_GAP: 'Field Verification Gap',
  MATERIAL_SUPPLY_GAP: 'Material Supply Gap',
  OTHER_UNCLEAR: 'Other Unclear',
};

export interface ClusterItem {
  id: string;
  department: string;
  category: string;
  location_level: LocationLevel;
  district: string | null;
  block: string | null;
  ward: string | null;
  size: number;
  repeat_rate: number;
  reopen_rate: number;
  fast_close_return_rate: number;
  impact: number;
  root_cause_code: RootCauseCode;
  root_cause_label: string;
  confidence: number;
  low_confidence: boolean;
  source: 'llm' | 'rules';
  status: ClusterStatus;
  first_seen: string;
  last_seen: string;
  latest_review_decision: ReviewDecision | null;
}

export interface ClusterListResponse {
  items: ClusterItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ReviewItem {
  decision: ReviewDecision;
  edited_code: RootCauseCode | null;
  note: string | null;
  created_at: string;
  reviewer_role: UserRole;
}

export interface TimelinePoint {
  created_at: string;
  closed_at: string | null;
  status: string;
  is_repeat: boolean;
}

export interface ClusterDetail extends ClusterItem {
  summary: string;
  root_cause_description: string;
  evidence_total: number;
  evidence_visible: number;
  reviews: ReviewItem[];
  timeline: TimelinePoint[];
  timeline_truncated: boolean;
}

export interface EvidenceItem {
  id: string;
  text_redacted: string;
  language: 'hi' | 'en' | 'mixed';
  created_at: string;
  closed_at: string | null;
  status: string;
  ward: string | null;
}

export interface EvidenceListResponse {
  items: EvidenceItem[];
  total: number;
  visible: number;
  limit: number;
  offset: number;
}

export interface ReviewCreateRequest {
  decision: ReviewDecision;
  edited_code?: RootCauseCode | null;
  note?: string | null;
}

export type InterventionStatus = 'proposed' | 'accepted' | 'in_progress' | 'done' | 'dropped';
export type MeasurementNote = 'measured' | 'baseline_only_pending_data' | 'not_applicable';

export interface ActionTemplate {
  template_id: string;
  action_text: string;
  owner_role: string;
  suggested_due_days: number;
}

export interface SuggestedActionsResponse {
  cluster_id: string;
  effective_root_cause_code: RootCauseCode;
  cause_origin: 'ai_hypothesis' | 'officer_edit' | 'rejected_fallback';
  templates: ActionTemplate[];
}

export interface InterventionCreateRequest {
  cluster_id: string;
  action_text: string;
  owner_role: string;
  due_date?: string | null;
  template_id?: string | null;
}

export interface InterventionItem {
  id: string;
  cluster_id: string;
  cluster_label: string;
  action_text: string;
  owner_role: string;
  status: InterventionStatus;
  due_date: string | null;
  created_at: string;
  closed_at: string | null;
  baseline_repeat_rate: number | null;
  baseline_window_count: number | null;
  post_repeat_rate: number | null;
  post_window_count: number | null;
  measurement_note: MeasurementNote;
  creator_role: UserRole;
}

export interface InterventionListResponse {
  items: InterventionItem[];
  total: number;
  limit: number;
  offset: number;
}

// ---------------------------------------------------------------------------
// Audit log
// ---------------------------------------------------------------------------

export interface AuditLogItem {
  id: string;
  timestamp: string;
  actor_id: string | null;
  action: string;
  entity: string;
  entity_id: string;
  input_hash: string | null;
  output_snapshot: Record<string, unknown> | null;
}

export interface AuditLogListResponse {
  items: AuditLogItem[];
  total: number;
  limit: number;
  offset: number;
}

// ---------------------------------------------------------------------------
// Alerts
// ---------------------------------------------------------------------------

export type AlertType = 'spike' | 'repeat_surge' | 'fast_close_return';
export type AlertSeverity = 'low' | 'medium' | 'high';

export const ALERT_TYPE_LABELS: Record<AlertType, string> = {
  spike: 'Volume spike',
  repeat_surge: 'Repeat surge',
  fast_close_return: 'Fast-close return',
};

export const ALERT_SEVERITY_ICONS: Record<AlertSeverity, string> = {
  low: '⚠',
  medium: '⚠⚠',
  high: '🔴',
};

export interface AlertItem {
  id: string;
  cluster_id: string;
  type: AlertType;
  severity: AlertSeverity;
  created_at: string;
  acknowledged: boolean;
}

export interface AlertListResponse {
  items: AlertItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface AcknowledgeResponse {
  id: string;
  acknowledged: boolean;
  already_acknowledged: boolean;
}

// ---------------------------------------------------------------------------
// Metrics
// ---------------------------------------------------------------------------

export interface MetricItem {
  name: string;
  formula: string;
  data_window: string;
  value: number | string | null;
  numerator: number | null;
  denominator: number | null;
  note: string | null;
  synthetic: boolean;
}

export interface MetricsResponse {
  metrics: MetricItem[];
  synthetic: boolean;
}

// ---------------------------------------------------------------------------
// Geo / Map
// ---------------------------------------------------------------------------

export interface GeoCell {
  district: string;
  block: string | null;
  ward: string | null;
  complaint_count: number;
  repeat_count: number;
  repeat_rate: number | null;
}

export interface GeoRepeatIntensityResponse {
  cells: GeoCell[];
  total_cells: number;
  synthetic: boolean;
}
