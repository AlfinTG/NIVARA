import { Link } from 'react-router-dom';
import type { ClusterItem } from '../api/types';
import { ConfidenceBadge } from './ConfidenceBadge';

export function formatClusterArea(item: Pick<ClusterItem, 'location_level' | 'district' | 'block' | 'ward'>): string {
  const code = item.ward ?? item.block ?? item.district ?? 'Unspecified';
  return `${item.location_level}: ${code}`;
}

export function ClusterRow({ cluster }: { cluster: ClusterItem }) {
  return (
    <li className="cluster-row-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
        <strong>
          <Link to={`/clusters/${cluster.id}`}>
            {cluster.department} — {cluster.category}
          </Link>
        </strong>
        <span className="badge">Status: {cluster.status}</span>
      </div>
      <div>
        <span>Area: {formatClusterArea(cluster)}</span>
        {' · '}
        <span>Size: {cluster.size}</span>
        {' · '}
        <span>Repeat rate: {Math.round(cluster.repeat_rate * 100)}%</span>
        {' · '}
        <span>Impact: {cluster.impact.toFixed(1)}</span>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
        <span>Hypothesis: {cluster.root_cause_label}</span>
        <ConfidenceBadge confidence={cluster.confidence} lowConfidence={cluster.low_confidence} />
      </div>
    </li>
  );
}
