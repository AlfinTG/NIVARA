import { Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './auth/AuthContext';
import { RequireAuth } from './auth/RequireAuth';
import { Layout } from './components/Layout';
import { AlertsPage } from './pages/AlertsPage';
import { AuditLogPage } from './pages/AuditLogPage';
import { ClusterDetailPage } from './pages/ClusterDetailPage';
import { ClustersListPage } from './pages/ClustersListPage';
import { InterventionsPage } from './pages/InterventionsPage';
import { MetricsPage } from './pages/MetricsPage';
import { MapPage } from './pages/MapPage';
import { OverviewPage } from './pages/OverviewPage';
import { SignInPage } from './pages/SignInPage';
import './styles/tokens.css';

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/signin" element={<SignInPage />} />
        <Route
          element={
            <RequireAuth allowedRoles={['officer', 'supervisor', 'admin']}>
              <Layout />
            </RequireAuth>
          }
        >
          <Route path="/" element={<Navigate to="/overview" replace />} />
          <Route path="/overview" element={<OverviewPage />} />
          <Route path="/clusters" element={<ClustersListPage />} />
          <Route path="/clusters/:id" element={<ClusterDetailPage />} />
          <Route path="/interventions" element={<InterventionsPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/metrics" element={<MetricsPage />} />
          <Route path="/map" element={<MapPage />} />
          <Route
            path="/audit"
            element={
              <RequireAuth allowedRoles={['admin']}>
                <AuditLogPage />
              </RequireAuth>
            }
          />
        </Route>
        <Route path="*" element={<Navigate to="/overview" replace />} />
      </Routes>
    </AuthProvider>
  );
}
