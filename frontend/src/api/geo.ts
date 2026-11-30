import { apiRequest } from './client';
import type { GeoRepeatIntensityResponse } from './types';

export async function getRepeatIntensity(): Promise<GeoRepeatIntensityResponse> {
  return apiRequest<GeoRepeatIntensityResponse>('/api/v1/geo/repeat-intensity');
}
