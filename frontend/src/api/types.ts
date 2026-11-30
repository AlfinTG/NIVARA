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
