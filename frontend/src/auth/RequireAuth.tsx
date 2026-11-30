import type { ReactNode } from 'react';
import { Navigate } from 'react-router-dom';
import type { UserRole } from '../api/types';
import { useAuth } from './AuthContext';

interface RequireAuthProps {
  allowedRoles?: UserRole[];
  children: ReactNode;
}

export function RequireAuth({ allowedRoles, children }: RequireAuthProps) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div aria-busy="true" aria-live="polite" className="loading-region">
        <p>Checking session...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/signin" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return (
      <section className="state-card" aria-labelledby="no-perm-heading">
        <h1 id="no-perm-heading" tabIndex={-1}>
          No permission
        </h1>
        <p>
          Your current role ({user.role}) does not have permission to view this page. Required role:{' '}
          {allowedRoles.join(' or ')}.
        </p>
      </section>
    );
  }

  return <>{children}</>;
}
