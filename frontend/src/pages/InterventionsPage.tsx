import { useCallback, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { ApiError } from '../api/client';
import { listInterventions, updateInterventionStatus } from '../api/interventions';
import type { InterventionItem, InterventionStatus } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';
import { InterventionCard } from '../components/InterventionCard';

const BOARD_COLUMNS: { status: InterventionStatus; title: string; subtitle: string }[] = [
  { status: 'proposed', title: 'प्रस्तावित / Proposed', subtitle: 'Departmental Hypothesis' },
  { status: 'accepted', title: 'स्वीकृत / Accepted', subtitle: 'Approved for Execution' },
  { status: 'in_progress', title: 'प्रगति में / In progress', subtitle: 'Field Deployment' },
  { status: 'done', title: 'पूर्ण / Done', subtitle: 'Outcome Measured' },
];

const ALL_STATUSES: InterventionStatus[] = [
  'proposed',
  'accepted',
  'in_progress',
  'done',
  'dropped',
];

export function InterventionsPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const statusFilter = (searchParams.get('status') as InterventionStatus | null) || '';

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<InterventionItem[]>([]);
  const [movingId, setMovingId] = useState<string | null>(null);
  const [liveMessage, setLiveMessage] = useState<string | null>(null);
  const [moveError, setMoveError] = useState<string | null>(null);
  const statusRegionRef = useRef<HTMLDivElement | null>(null);

  const loadBoard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listInterventions({
        limit: 100,
        offset: 0,
        status: statusFilter || undefined,
      });
      setItems(res.items);
    } catch {
      setError('Could not load interventions. Please try again.');
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    void loadBoard();
  }, [loadBoard]);

  async function handleMove(id: string, nextStatus: InterventionStatus) {
    if (movingId) return;
    setMovingId(id);
    setMoveError(null);
    setLiveMessage(null);
    try {
      const updated = await updateInterventionStatus(id, nextStatus);
      setItems((prev) => prev.map((it) => (it.id === id ? updated : it)));
      setLiveMessage(`Intervention moved to ${updated.status}.`);
      statusRegionRef.current?.focus();
    } catch (err) {
      if (err instanceof ApiError) {
        setMoveError(err.message);
      } else {
        setMoveError('Could not update intervention status.');
      }
    } finally {
      setMovingId(null);
    }
  }

  function handleFilterChange(val: string) {
    const next = new URLSearchParams(searchParams);
    if (val) {
      next.set('status', val);
    } else {
      next.delete('status');
    }
    setSearchParams(next);
  }

  const droppedItems = items.filter((it) => it.status === 'dropped');
  const activeCount = items.filter(
    (it) => it.status === 'proposed' || it.status === 'accepted' || it.status === 'in_progress'
  ).length;
  const doneItems = items.filter((it) => it.status === 'done');
  const measuredItems = doneItems.filter(
    (it) => it.baseline_repeat_rate !== null && it.post_repeat_rate !== null
  );
  const avgRepeatDeltaPct =
    measuredItems.length > 0
      ? Math.round(
          (measuredItems.reduce(
            (sum, it) => sum + ((it.post_repeat_rate ?? 0) - (it.baseline_repeat_rate ?? 0)),
            0
          ) /
            measuredItems.length) *
            100
        )
      : null;

  return (
    <div>
      <div className="page-hero">
        <div>
          <div className="eyebrow-row">
            <span className="eyebrow-badge eyebrow-badge-primary">CIVIC RESOLUTION LIFECYCLE</span>
            <span className="eyebrow-meta">प्रशासनिक कार्यवाही व सुधार बोर्ड</span>
          </div>
          <h1 tabIndex={-1}>Interventions</h1>
          <p className="summary-def">
            Track structural preventive actions from departmental root-cause hypothesis to verified
            citizen outcome.
          </p>
        </div>

        <div className="stats-strip" aria-label="Intervention summary statistics">
          <div className="stats-strip-item">
            <span className="stats-strip-val">{activeCount}</span>
            <span className="stats-strip-lbl">Active Measures</span>
          </div>
          <div className="stats-strip-item">
            <span className="stats-strip-val" style={{ color: 'var(--color-secondary)' }}>
              {avgRepeatDeltaPct !== null ? `${avgRepeatDeltaPct}%` : '—'}
            </span>
            <span className="stats-strip-lbl">Avg Repeat Change</span>
          </div>
          <div className="stats-strip-item">
            <span className="stats-strip-val">{doneItems.length}</span>
            <span className="stats-strip-lbl">Verified Closes</span>
          </div>
        </div>
      </div>

      <div className="filters-bar" role="region" aria-label="Intervention filters">
        <div className="field-group" style={{ marginBottom: 0 }}>
          <label htmlFor="filter-intervention-status">Status / स्थिति</label>
          <select
            id="filter-intervention-status"
            value={statusFilter}
            onChange={(e) => handleFilterChange(e.target.value)}
          >
            <option value="">All statuses</option>
            {ALL_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div ref={statusRegionRef} tabIndex={-1} aria-live="polite" style={{ marginBottom: '0.75rem' }}>
        {liveMessage && <p className="success-box">{liveMessage}</p>}
        {moveError && <ErrorBanner message={moveError} />}
      </div>

      {loading ? (
        <div aria-busy="true" aria-live="polite">
          <div className="skeleton-box" style={{ width: '80%' }} />
          <div className="skeleton-box" style={{ width: '90%' }} />
        </div>
      ) : error ? (
        <ErrorBanner message={error} onRetry={() => void loadBoard()} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No interventions yet"
          message="No preventive interventions match your scope or filter."
          nextStep="Open a cluster from Overview or Clusters to create an intervention from a template."
        />
      ) : (
        <>
          <div className="board-grid">
            {BOARD_COLUMNS.map((col) => {
              const colItems = items.filter((it) => it.status === col.status);
              const headingId = `col-${col.status}`;
              return (
                <section
                  key={col.status}
                  className="board-column"
                  aria-labelledby={headingId}
                >
                  <div className="board-column-header">
                    <div>
                      <h2 id={headingId}>{col.title}</h2>
                      <span style={{ fontSize: '0.7rem', color: 'var(--color-text-secondary)' }}>
                        {col.subtitle}
                      </span>
                    </div>
                    <span className="badge badge-primary">{colItems.length}</span>
                  </div>
                  {colItems.length === 0 ? (
                    <p className="summary-def">None in this stage.</p>
                  ) : (
                    colItems.map((it) => (
                      <InterventionCard
                        key={it.id}
                        item={it}
                        userRole={user?.role ?? 'admin'}
                        pending={movingId === it.id}
                        onMove={(id, next) => void handleMove(id, next)}
                      />
                    ))
                  )}
                </section>
              );
            })}
          </div>

          <section aria-labelledby="col-dropped" className="card">
            <h2 id="col-dropped" style={{ marginTop: 0 }}>
              Dropped ({droppedItems.length})
            </h2>
            {droppedItems.length === 0 ? (
              <p className="summary-def">No dropped interventions.</p>
            ) : (
              droppedItems.map((it) => (
                <InterventionCard
                  key={it.id}
                  item={it}
                  userRole={user?.role ?? 'admin'}
                  pending={movingId === it.id}
                  onMove={(id, next) => void handleMove(id, next)}
                />
              ))
            )}
          </section>
        </>
      )}
    </div>
  );
}
