import { useEffect } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { SyntheticBanner } from './SyntheticBanner';

function getPageTitle(pathname: string): string {
  if (pathname.startsWith('/audit')) return 'Audit log - Nivara';
  if (pathname.startsWith('/alerts')) return 'Alerts - Nivara';
  if (pathname.startsWith('/metrics')) return 'Metrics - Nivara';
  if (pathname.startsWith('/map')) return 'Map - Nivara';
  if (pathname.startsWith('/interventions')) return 'Interventions - Nivara';
  if (pathname.startsWith('/clusters/')) return 'Cluster detail - Nivara';
  if (pathname.startsWith('/clusters')) return 'Clusters - Nivara';
  return 'Overview - Nivara';
}

export function Layout() {
  const { user, signOut } = useAuth();
  const location = useLocation();

  useEffect(() => {
    document.title = getPageTitle(location.pathname);
    const h1 = document.querySelector('main h1');
    if (h1 instanceof HTMLElement) {
      if (!h1.hasAttribute('tabindex')) {
        h1.setAttribute('tabindex', '-1');
      }
      h1.focus();
    }
  }, [location.pathname]);

  const isOverview = location.pathname === '/overview' || location.pathname === '/';
  const isClusters = location.pathname.startsWith('/clusters');
  const isInterventions = location.pathname.startsWith('/interventions');
  const isAlerts = location.pathname.startsWith('/alerts');
  const isAuditLog = location.pathname.startsWith('/audit');
  const isMetrics = location.pathname.startsWith('/metrics');
  const isMap = location.pathname.startsWith('/map');

  return (
    <div>
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      <header className="app-header">
        <SyntheticBanner />
        <div className="header-bar">
          <span className="brand-title">Nivara</span>
          {user && (
            <div className="header-user">
              <span>
                Signed in as {user.role}
                {user.district_scope ? ` (${user.district_scope})` : ''}
              </span>
              <button type="button" className="btn" onClick={signOut}>
                Sign out
              </button>
            </div>
          )}
        </div>
      </header>
      <div className="app-shell">
        <nav className="side-nav" aria-label="Main navigation">
          <ul>
            <li>
              <Link to="/overview" aria-current={isOverview ? 'page' : undefined}>
                Overview
              </Link>
            </li>
            <li>
              <Link to="/clusters" aria-current={isClusters ? 'page' : undefined}>
                Clusters
              </Link>
            </li>
            <li>
              <Link to="/interventions" aria-current={isInterventions ? 'page' : undefined}>
                Interventions
              </Link>
            </li>
            <li>
              <Link to="/alerts" aria-current={isAlerts ? 'page' : undefined}>
                Alerts
              </Link>
            </li>
            <li>
              <Link to="/metrics" aria-current={isMetrics ? 'page' : undefined}>
                Metrics
              </Link>
            </li>
            <li>
              <Link to="/map" aria-current={isMap ? 'page' : undefined}>
                Map
              </Link>
            </li>
            {user?.role === 'admin' && (
              <li>
                <Link to="/audit" aria-current={isAuditLog ? 'page' : undefined}>
                  Audit log
                </Link>
              </li>
            )}
          </ul>
        </nav>
        <main id="main-content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
