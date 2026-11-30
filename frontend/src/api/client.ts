import type { StandardErrorBody } from './types';

const TOKEN_KEY = 'nivara_access_token';
const BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://localhost:8000';

export class ApiError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown> | unknown[];

  constructor(status: number, body: StandardErrorBody) {
    super(body.message);
    this.status = status;
    this.code = body.code;
    this.details = body.details;
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(fn: (() => void) | null): void {
  unauthorizedHandler = fn;
}

export function getStoredToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearStoredToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuthRedirect?: boolean } = {}
): Promise<T> {
  const { skipAuthRedirect, headers: extraHeaders, ...rest } = options;
  const token = getStoredToken();
  const headers: Record<string, string> = {
    ...(extraHeaders as Record<string, string> | undefined),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  if (rest.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }

  const res = await fetch(`${BASE_URL}${path}`, {
    ...rest,
    headers,
  });

  if (!res.ok) {
    let parsed: StandardErrorBody = {
      code: 'HTTP_ERROR',
      message: 'Request failed. Please try again.',
      details: {},
    };
    try {
      const json = (await res.json()) as Partial<StandardErrorBody>;
      if (json && typeof json.message === 'string' && typeof json.code === 'string') {
        parsed = {
          code: json.code,
          message: json.message,
          details: json.details ?? {},
        };
      }
    } catch {
      // keep generic error body
    }

    if (res.status === 401 && !skipAuthRedirect) {
      clearStoredToken();
      if (unauthorizedHandler) {
        unauthorizedHandler();
      }
    }
    throw new ApiError(res.status, parsed);
  }

  return (await res.json()) as T;
}
