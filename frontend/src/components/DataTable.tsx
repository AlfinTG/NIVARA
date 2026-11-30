import { Link } from 'react-router-dom';
import type { ClusterSort } from '../api/clusters';
import type { ClusterItem } from '../api/types';
import { formatClusterArea } from './ClusterRow';
import { ConfidenceBadge } from './ConfidenceBadge';

interface DataTableProps {
  items: ClusterItem[];
  sort: ClusterSort;
  onSortChange: (nextSort: ClusterSort) => void;
}

const SORTABLE_COLUMNS: { key: ClusterSort; label: string }[] = [
  { key: 'impact_desc', label: 'Impact' },
  { key: 'size_desc', label: 'Size' },
  { key: 'repeat_rate_desc', label: 'Repeat rate' },
  { key: 'confidence_asc', label: 'Confidence' },
  { key: 'last_seen_desc', label: 'Last seen' },
];

export function DataTable({ items, sort, onSortChange }: DataTableProps) {
  function ariaSortFor(col: ClusterSort): 'ascending' | 'descending' | 'none' {
    if (sort !== col) return 'none';
    return col === 'confidence_asc' ? 'ascending' : 'descending';
  }

  return (
    <table className="data-table">
      <thead>
        <tr>
          <th scope="col">Service</th>
          <th scope="col">Area</th>
          <th scope="col">Hypothesis</th>
          {SORTABLE_COLUMNS.map((col) => (
            <th key={col.key} scope="col" aria-sort={ariaSortFor(col.key)}>
              <button
                type="button"
                className="sort-btn"
                onClick={() => onSortChange(col.key)}
              >
                <span>{col.label}</span>
                {sort === col.key && (
                  <span aria-hidden="true">{col.key === 'confidence_asc' ? '↑' : '↓'}</span>
                )}
              </button>
            </th>
          ))}
          <th scope="col">Status</th>
        </tr>
      </thead>
      <tbody>
        {items.map((cl) => (
          <tr key={cl.id}>
            <td>
              <Link to={`/clusters/${cl.id}`}>
                {cl.department} — {cl.category}
              </Link>
            </td>
            <td>{formatClusterArea(cl)}</td>
            <td>{cl.root_cause_label}</td>
            <td>{cl.impact.toFixed(1)}</td>
            <td>{cl.size}</td>
            <td>{Math.round(cl.repeat_rate * 100)}%</td>
            <td>
              <ConfidenceBadge confidence={cl.confidence} lowConfidence={cl.low_confidence} />
            </td>
            <td>{new Date(cl.last_seen).toLocaleDateString('en-IN')}</td>
            <td>{cl.status}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
