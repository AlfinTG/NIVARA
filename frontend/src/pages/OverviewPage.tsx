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

  const avgRepeatRate =
    topClusters.length > 0
      ? Math.round(
          (topClusters.reduce((sum, c) => sum + c.repeat_rate, 0) / topClusters.length) * 100
        )
      : 0;
  const totalComplaintsInTop = topClusters.reduce((sum, c) => sum + c.size, 0);

  return (
    <div>
      <div className="page-hero">
        <div>
          <div className="eyebrow-row">
            <span className="eyebrow-badge">प्रशासनिक विश्लेषण Dashboard</span>
            <span className="eyebrow-meta">Systemic Grievance Prioritization Engine</span>
          </div>
          <h1 tabIndex={-1}>Overview</h1>
          <p className="summary-def" style={{ maxWidth: '46rem' }}>
            अवलोकन व प्राथमिकता विश्लेषण — Fix-first queue of recurring grievance clusters ranked by
            impact (cluster size times repeat rate).
          </p>
        </div>
        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          <Link to="/clusters" className="btn">
            Browse all clusters
          </Link>
          <Link to="/interventions" className="btn btn-primary">
            Interventions board
          </Link>
        </div>
      </div>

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
          <section aria-label="Key summary metrics" className="summary-grid">
            <SummaryTile
              label="Clusters to review"
              bilingualLabel="समीक्षा हेतु सक्रिय क्लस्टर"
              value={newCount}
              definition="Clusters in your scope with status new."
              iconText="!"
            />
            <SummaryTile
              label="Clusters in scope"
              bilingualLabel="कुल क्लस्टर"
              value={totalCount}
              definition="Total recurring complaint clusters visible to your role."
              iconText="#"
            />
            <SummaryTile
              label="Top-10 avg repeat rate"
              bilingualLabel="औसत पुनरावृत्ति दर"
              value={`${avgRepeatRate}%`}
              definition="Mean repeat rate across the top 10 priority clusters."
              iconText="%"
            />
            <SummaryTile
              label="Complaints in top 10"
              bilingualLabel="शीर्ष 10 में कुल शिकायतें"
              value={totalComplaintsInTop}
              definition="Total grievance volume represented by the top 10 clusters."
              iconText="Σ"
            />
          </section>

          <div className="section-header-card">
            <div>
              <h2 style={{ margin: 0, color: 'var(--color-primary)' }}>
                Top clusters by impact — प्राथमिकता सूची (Fix First)
              </h2>
              <p className="summary-def" style={{ marginTop: '0.25rem' }}>
                Root-cause clusters ranked by public impact and repeat failure volume.
              </p>
            </div>
            <span className="badge">Sorting: Impact (Size × Repeat Rate)</span>
          </div>

          {topClusters.length === 0 ? (
            <EmptyState
              title="No clusters in scope"
              message="No recurring grievance clusters were found for your scope."
              nextStep="Upload complaint data and run the pipeline to populate clusters."
            />
          ) : (
            <>
              <ol className="cluster-list">
                {topClusters.map((cl, idx) => (
                  <ClusterRow key={cl.id} cluster={cl} rank={idx + 1} />
                ))}
              </ol>
              <p style={{ marginTop: '1rem' }}>
                <Link to="/clusters" className="btn">
                  View all clusters
                </Link>
              </p>
            </>
          )}
        </>
      )}

      <AlertsSidePanel />
    </div>
  );
}
