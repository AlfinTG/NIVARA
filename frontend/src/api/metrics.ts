import { apiRequest } from './client';
import type { MetricsResponse } from './types';

export async function getMetrics(): Promise<MetricsResponse> {
  return apiRequest<MetricsResponse>('/api/v1/metrics');
}
