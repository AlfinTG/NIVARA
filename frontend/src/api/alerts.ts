import { apiRequest } from './client';
import type { AcknowledgeResponse, AlertListResponse } from './types';

export interface AlertListParams {
  limit?: number;
  offset?: number;
}

export async function listAlerts(params: AlertListParams = {}): Promise<AlertListResponse> {
  const qs = new URLSearchParams();
  if (params.limit !== undefined) qs.set('limit', String(params.limit));
  if (params.offset !== undefined) qs.set('offset', String(params.offset));
  const query = qs.toString();
  return apiRequest<AlertListResponse>(`/api/v1/alerts${query ? `?${query}` : ''}`);
}

export async function acknowledgeAlert(alertId: string): Promise<AcknowledgeResponse> {
  return apiRequest<AcknowledgeResponse>(`/api/v1/alerts/${alertId}/acknowledge`, {
    method: 'POST',
  });
}
