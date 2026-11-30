import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listClusters } from '../api/clusters';
import type { ClusterItem } from '../api/types';
import { AlertsSidePanel } from '../components/AlertsSidePanel';
import { ClusterRow } from '../components/ClusterRow';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';
import { SummaryTile } from '../components/SummaryTile';

export function OverviewPage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [newCount, setNewCount] = useState(0);
  const [totalCount, setTotalCount] = useState(0);
  const [topClusters, setTopClusters] = useState<ClusterItem[]>([]);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [topRes, newRes] = await Promise.all([
        listClusters({ limit: 10, offset: 0, sort: 'impact_desc' }),
        listClusters({ limit: 1, offset: 0, status: 'new' }),
      ]);
      setTopClusters(topRes.items);
      setTotalCount(topRes.total);
      setNewCount(newRes.total);
    } catch {
      setError('Could not load the priority queue. Please try again.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  return (
    <div>
      <h1 tabIndex={-1}>Overview</h1>
      <p className="summary-def" style={{ marginBottom: '1.25rem' }}>
        Fix-first queue of recurring grievance clusters ranked by impact (cluster size times repeat
        rate).
      </p>

      {loading ? (
        <div aria-busy="true" aria-live="polite">
          <div className="skeleton-box" style={{ width: '60%' }} />
          <div className="skeleton-box" style={{ width: '90%' }} />
          <div className="skeleton-box" style={{ width: '80%' }} />
        </div>
      ) : error ? (
        <ErrorBanner message={error} onRetry={() => void loadOverview()} />
      ) : (
        <>
          <div className="summary-grid">
            <SummaryTile
              label="Clusters to review"
              value={newCount}
              definition="Clusters in your scope with status new."
            />
            <SummaryTile
              label="Clusters in scope"
              value={totalCount}
              definition="Total recurring complaint clusters visible to your role."
            />
          </div>

          <h2>Top clusters by impact</h2>
          {topClusters.length === 0 ? (
            <EmptyState
              title="No clusters in scope"
              message="No recurring grievance clusters were found for your scope."
              nextStep="Upload complaint data and run the pipeline to populate clusters."
            />
          ) : (
            <>
              <ol className="cluster-list">
                {topClusters.map((cl) => (
                  <ClusterRow key={cl.id} cluster={cl} />
                ))}
              </ol>
              <p style={{ marginTop: '1rem' }}>
                <Link to="/clusters">View all clusters</Link>
              </p>
            </>
          )}
        </>
      )}

      <AlertsSidePanel />
    </div>
  );
}
