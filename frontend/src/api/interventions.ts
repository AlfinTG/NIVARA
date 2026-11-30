import { apiRequest } from './client';
import type {
  InterventionCreateRequest,
  InterventionItem,
  InterventionListResponse,
  InterventionStatus,
  SuggestedActionsResponse,
} from './types';

export async function getSuggestedActions(clusterId: string): Promise<SuggestedActionsResponse> {
  return apiRequest<SuggestedActionsResponse>(
    `/api/v1/clusters/${encodeURIComponent(clusterId)}/suggested-actions`
  );
}

export async function createIntervention(
  payload: InterventionCreateRequest
): Promise<InterventionItem> {
  return apiRequest<InterventionItem>('/api/v1/interventions', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function listInterventions(
  params: { limit?: number; offset?: number; status?: InterventionStatus | ''; cluster_id?: string } = {}
): Promise<InterventionListResponse> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set('limit', String(params.limit));
  if (params.offset !== undefined) qs.set('offset', String(params.offset));
  if (params.status) qs.set('status', params.status);
  if (params.cluster_id) qs.set('cluster_id', params.cluster_id);
  const queryStr = qs.toString();
  return apiRequest<InterventionListResponse>(
    `/api/v1/interventions${queryStr ? `?${queryStr}` : ''}`
  );
}

export async function updateInterventionStatus(
  interventionId: string,
  status: InterventionStatus
): Promise<InterventionItem> {
  return apiRequest<InterventionItem>(
    `/api/v1/interventions/${encodeURIComponent(interventionId)}/status`,
    {
      method: 'PATCH',
      body: JSON.stringify({ status }),
    }
  );
}
