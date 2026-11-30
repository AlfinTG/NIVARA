import { Link } from 'react-router-dom';
import type { ClusterItem } from '../api/types';
import { ConfidenceBadge } from './ConfidenceBadge';

export function formatClusterArea(
  item: Pick<ClusterItem, 'location_level' | 'district' | 'block' | 'ward'>
): string {
  const code = item.ward ?? item.block ?? item.district ?? 'Unspecified';
  return `${item.location_level}: ${code}`;
}

export function ClusterRow({ cluster, rank }: { cluster: ClusterItem; rank?: number }) {
  const repeatPct = Math.round(cluster.repeat_rate * 100);
  const isCritical = repeatPct >= 40 || cluster.impact >= 10;
  const rankBadgeClass = isCritical
    ? 'rank-badge rank-badge-critical'
    : repeatPct >= 20
      ? 'rank-badge rank-badge-elevated'
      : 'rank-badge';

  return (
    <li className="cluster-row-card">
      <div className="cluster-row-layout">
        <div className="cluster-row-main">
          {rank !== undefined && (
            <div className={rankBadgeClass} aria-label={`Rank ${rank}`}>
              <span className="rank-badge-label">RANK</span>
              <span className="rank-badge-num">#{rank}</span>
              <span className="rank-badge-label">{isCritical ? 'CRITICAL' : 'ACTIVE'}</span>
            </div>
          )}
          <div style={{ flex: 1, minWidth: 0 }}>
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                alignItems: 'center',
                gap: '0.5rem',
                marginBottom: '0.35rem',
              }}
            >
              <strong style={{ fontSize: '1.05rem', fontFamily: 'var(--font-headline)' }}>
                <Link to={`/clusters/${cluster.id}`} style={{ color: 'var(--color-primary)' }}>
                  {cluster.department} — {cluster.category}
                </Link>
              </strong>
              <span className="badge">{formatClusterArea(cluster)}</span>
              <span className="badge">Status: {cluster.status}</span>
            </div>

            <div className="cluster-meta-chips" style={{ marginBottom: '0.5rem' }}>
              <span>
                <strong>Size:</strong> {cluster.size} complaints
              </span>
              <span>
                <strong>Repeat rate:</strong> {repeatPct}%
              </span>
              <span>
                <strong>Impact:</strong> {cluster.impact.toFixed(1)}
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
              <span style={{ fontSize: '0.875rem', fontWeight: 600 }}>
                Hypothesis: {cluster.root_cause_label}
              </span>
              <ConfidenceBadge
                confidence={cluster.confidence}
                lowConfidence={cluster.low_confidence}
              />
            </div>
          </div>
        </div>

        <Link to={`/clusters/${cluster.id}`} className="btn btn-primary">
          Open cluster →
        </Link>
      </div>
    </li>
  );
}
