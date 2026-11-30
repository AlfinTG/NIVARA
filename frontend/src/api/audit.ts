import { apiRequest } from './client';
import type { AuditLogListResponse } from './types';

export interface AuditLogParams {
  entity?: string;
  entity_id?: string;
  action?: string;
  actor_id?: string;
  date_from?: string;
  date_to?: string;
  limit?: number;
  offset?: number;
}

export async function listAuditLogs(params: AuditLogParams = {}): Promise<AuditLogListResponse> {
  const qs = new URLSearchParams();
  if (params.entity) qs.set('entity', params.entity);
  if (params.entity_id) qs.set('entity_id', params.entity_id);
  if (params.action) qs.set('action', params.action);
  if (params.actor_id) qs.set('actor_id', params.actor_id);
  if (params.date_from) qs.set('date_from', params.date_from);
  if (params.date_to) qs.set('date_to', params.date_to);
  if (params.limit !== undefined) qs.set('limit', String(params.limit));
  if (params.offset !== undefined) qs.set('offset', String(params.offset));
  const query = qs.toString();
  return apiRequest<AuditLogListResponse>(`/api/v1/audit${query ? `?${query}` : ''}`);
}
