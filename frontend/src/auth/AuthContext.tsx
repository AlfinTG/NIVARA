/**
 * Auth context holding the authenticated user from GET /auth/me.
 *
 * Security note on token storage:
 * The access token is stored in sessionStorage. Known limit: sessionStorage is
 * readable by any script on the page, so no third-party scripts are allowed and
 * React must never render untrusted HTML (never use dangerouslySetInnerHTML).
 */
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { fetchCurrentUser, login as apiLogin } from '../api/auth';
import {
  clearStoredToken,
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from '../api/client';
import type { CurrentUser } from '../api/types';

interface AuthContextValue {
  user: CurrentUser | null;
  loading: boolean;
  sessionMessage: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => void;
  clearSessionMessage: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [loading, setLoading] = useState<boolean>(() => Boolean(getStoredToken()));
  const [sessionMessage, setSessionMessage] = useState<string | null>(null);

  const handleUnauthorized = useCallback(() => {
    clearStoredToken();
    setUser(null);
    setSessionMessage('Please sign in again.');
    navigate('/signin', { replace: true });
  }, [navigate]);

  useEffect(() => {
    setUnauthorizedHandler(handleUnauthorized);
    return () => setUnauthorizedHandler(null);
  }, [handleUnauthorized]);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    fetchCurrentUser()
      .then((me) => {
        if (!cancelled) {
          setUser(me);
        }
      })
      .catch(() => {
        if (!cancelled) {
          clearStoredToken();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const signIn = useCallback(async (email: string, password: string) => {
    const tokenRes = await apiLogin(email, password);
    setStoredToken(tokenRes.access_token);
    const me = await fetchCurrentUser();
    setSessionMessage(null);
    setUser(me);
  }, []);

  const signOut = useCallback(() => {
    clearStoredToken();
    setUser(null);
    setSessionMessage(null);
    navigate('/signin', { replace: true });
  }, [navigate]);

  const clearSessionMessage = useCallback(() => {
    setSessionMessage(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, loading, sessionMessage, signIn, signOut, clearSessionMessage }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
