import { apiRequest } from './client';
import type {
  ClusterDetail,
  ClusterListResponse,
  ClusterStatus,
  EvidenceListResponse,
  ReviewCreateRequest,
  ReviewItem,
  RootCauseCode,
} from './types';

export type ClusterSort =
  | 'impact_desc'
  | 'size_desc'
  | 'repeat_rate_desc'
  | 'confidence_asc'
  | 'last_seen_desc';

export interface ClusterQueryParams {
  limit?: number;
  offset?: number;
  sort?: ClusterSort;
  department_id?: string;
  district?: string;
  root_cause_code?: RootCauseCode | '';
  status?: ClusterStatus | '';
}

export async function listClusters(params: ClusterQueryParams = {}): Promise<ClusterListResponse> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set('limit', String(params.limit));
  if (params.offset !== undefined) qs.set('offset', String(params.offset));
  if (params.sort) qs.set('sort', params.sort);
  if (params.department_id) qs.set('department_id', params.department_id);
  if (params.district) qs.set('district', params.district);
  if (params.root_cause_code) qs.set('root_cause_code', params.root_cause_code);
  if (params.status) qs.set('status', params.status);

  const queryStr = qs.toString();
  return apiRequest<ClusterListResponse>(`/api/v1/clusters${queryStr ? `?${queryStr}` : ''}`);
}

export async function getClusterDetail(clusterId: string): Promise<ClusterDetail> {
  return apiRequest<ClusterDetail>(`/api/v1/clusters/${encodeURIComponent(clusterId)}`);
}

export async function listClusterEvidence(
  clusterId: string,
  params: { limit?: number; offset?: number } = {}
): Promise<EvidenceListResponse> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set('limit', String(params.limit));
  if (params.offset !== undefined) qs.set('offset', String(params.offset));
  const queryStr = qs.toString();
  return apiRequest<EvidenceListResponse>(
    `/api/v1/clusters/${encodeURIComponent(clusterId)}/evidence${queryStr ? `?${queryStr}` : ''}`
  );
}

export async function submitClusterReview(
  clusterId: string,
  payload: ReviewCreateRequest
): Promise<ReviewItem> {
  return apiRequest<ReviewItem>(`/api/v1/clusters/${encodeURIComponent(clusterId)}/reviews`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}
