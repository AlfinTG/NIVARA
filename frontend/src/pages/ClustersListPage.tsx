import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { listClusters, type ClusterSort } from '../api/clusters';
import {
  ROOT_CAUSE_LABELS,
  type ClusterItem,
  type ClusterStatus,
  type RootCauseCode,
} from '../api/types';
import { DataTable } from '../components/DataTable';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';

const PAGE_SIZE = 20;
const DISTRICTS = ['Bhopal', 'Indore', 'Jabalpur', 'Gwalior', 'Ujjain'];
const STATUSES: ClusterStatus[] = ['new', 'reviewed', 'actioned', 'resolved'];
const CAUSES = Object.keys(ROOT_CAUSE_LABELS) as RootCauseCode[];

export function ClustersListPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<ClusterItem[]>([]);
  const [total, setTotal] = useState(0);

  const sort = (searchParams.get('sort') as ClusterSort | null) || 'impact_desc';
  const district = searchParams.get('district') || '';
  const departmentId = searchParams.get('department_id') || '';
  const rootCause = (searchParams.get('root_cause_code') as RootCauseCode | null) || '';
  const status = (searchParams.get('status') as ClusterStatus | null) || '';
  const offset = Math.max(0, Number(searchParams.get('offset') || '0') || 0);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listClusters({
        limit: PAGE_SIZE,
        offset,
        sort,
        department_id: departmentId || undefined,
        district: district || undefined,
        root_cause_code: rootCause || undefined,
        status: status || undefined,
      });
      setItems(res.items);
      setTotal(res.total);
    } catch {
      setError('Could not load clusters. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [departmentId, district, offset, rootCause, sort, status]);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  function updateParam(key: string, value: string, resetOffset = true) {
    const next = new URLSearchParams(searchParams);
    if (value) {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    if (resetOffset) {
      next.set('offset', '0');
    }
    setSearchParams(next);
  }

  return (
    <div>
      <h1 tabIndex={-1}>Clusters</h1>

      <div className="filters-bar" role="region" aria-label="Cluster filters">
        <div className="field-group" style={{ marginBottom: 0 }}>
          <label htmlFor="filter-district">District</label>
          <select
            id="filter-district"
            value={district}
            onChange={(e) => updateParam('district', e.target.value)}
          >
            <option value="">All districts</option>
            {DISTRICTS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>

        <div className="field-group" style={{ marginBottom: 0 }}>
          <label htmlFor="filter-cause">Root cause</label>
          <select
            id="filter-cause"
            value={rootCause}
            onChange={(e) => updateParam('root_cause_code', e.target.value)}
          >
            <option value="">All causes</option>
            {CAUSES.map((c) => (
              <option key={c} value={c}>
                {ROOT_CAUSE_LABELS[c]}
              </option>
            ))}
          </select>
        </div>

        <div className="field-group" style={{ marginBottom: 0 }}>
          <label htmlFor="filter-status">Status</label>
          <select
            id="filter-status"
            value={status}
            onChange={(e) => updateParam('status', e.target.value)}
          >
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div className="field-group" style={{ marginBottom: 0 }}>
          <label htmlFor="filter-dept">Department ID</label>
          <input
            id="filter-dept"
            type="text"
            placeholder="Optional UUID"
            value={departmentId}
            onChange={(e) => updateParam('department_id', e.target.value.trim())}
          />
        </div>
      </div>

      {loading ? (
        <div aria-busy="true" aria-live="polite">
          <div className="skeleton-box" style={{ width: '100%' }} />
          <div className="skeleton-box" style={{ width: '90%' }} />
          <div className="skeleton-box" style={{ width: '85%' }} />
        </div>
      ) : error ? (
        <ErrorBanner message={error} onRetry={() => void loadList()} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No matching clusters"
          message="No clusters match the selected filters in your scope."
          nextStep="Clear or adjust filters to view available clusters."
        />
      ) : (
        <>
          <p className="summary-def" style={{ marginBottom: '0.75rem' }}>
            Showing {offset + 1} to {Math.min(offset + items.length, total)} of {total} clusters
          </p>
          <DataTable
            items={items}
            sort={sort}
            onSortChange={(nextSort) => updateParam('sort', nextSort)}
          />
          <div className="pagination-bar">
            <button
              type="button"
              className="btn"
              disabled={offset === 0}
              onClick={() => updateParam('offset', String(Math.max(0, offset - PAGE_SIZE)), false)}
            >
              Previous
            </button>
            <span>
              Page {Math.floor(offset / PAGE_SIZE) + 1} of {Math.max(1, Math.ceil(total / PAGE_SIZE))}
            </span>
            <button
              type="button"
              className="btn"
              disabled={offset + PAGE_SIZE >= total}
              onClick={() => updateParam('offset', String(offset + PAGE_SIZE), false)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
