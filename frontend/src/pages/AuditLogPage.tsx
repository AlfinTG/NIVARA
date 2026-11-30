import { useCallback, useEffect, useReducer, useRef } from 'react';
import { listAuditLogs, type AuditLogParams } from '../api/audit';
import type { AuditLogItem, AuditLogListResponse } from '../api/types';

// ---------------------------------------------------------------------------
// State machine
// ---------------------------------------------------------------------------

type State =
  | { phase: 'idle' }
  | { phase: 'loading' }
  | { phase: 'error'; message: string }
  | { phase: 'done'; data: AuditLogListResponse };

type Action =
  | { type: 'FETCH' }
  | { type: 'OK'; data: AuditLogListResponse }
  | { type: 'ERR'; message: string };

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'FETCH':
      return { phase: 'loading' };
    case 'OK':
      return { phase: 'done', data: action.data };
    case 'ERR':
      return { phase: 'error', message: action.message };
    default:
      return state;
  }
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const PAGE_SIZE = 50;

function formatTimestamp(ts: string): string {
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return ts;
  }
}

function SnapshotCell({ snap }: { snap: Record<string, unknown> | null }) {
  if (!snap) return <span aria-label="No snapshot">—</span>;
  const keys = Object.keys(snap);
  if (keys.length === 0) return <span aria-label="Empty snapshot">{'{}'}</span>;
  return (
    <details>
      <summary>{keys.length} key{keys.length !== 1 ? 's' : ''}</summary>
      <pre style={{ fontSize: '0.75rem', margin: 0 }}>{JSON.stringify(snap, null, 2)}</pre>
    </details>
  );
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export function AuditLogPage() {
  const [state, dispatch] = useReducer(reducer, { phase: 'idle' });

  // Filter form state
  const entityRef = useRef<HTMLInputElement>(null);
  const entityIdRef = useRef<HTMLInputElement>(null);
  const actionRef = useRef<HTMLInputElement>(null);
  const actorIdRef = useRef<HTMLInputElement>(null);
  const dateFromRef = useRef<HTMLInputElement>(null);
  const dateToRef = useRef<HTMLInputElement>(null);

  const [page, setPage] = useReducer((_: number, next: number) => next, 0);

  const buildParams = useCallback((): AuditLogParams => ({
    entity: entityRef.current?.value.trim() || undefined,
    entity_id: entityIdRef.current?.value.trim() || undefined,
    action: actionRef.current?.value.trim() || undefined,
    actor_id: actorIdRef.current?.value.trim() || undefined,
    date_from: dateFromRef.current?.value || undefined,
    date_to: dateToRef.current?.value || undefined,
    limit: PAGE_SIZE,
    offset: page * PAGE_SIZE,
  }), [page]);

  const fetchLogs = useCallback(async () => {
    dispatch({ type: 'FETCH' });
    try {
      const data = await listAuditLogs(buildParams());
      dispatch({ type: 'OK', data });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to load audit log.';
      dispatch({ type: 'ERR', message: msg });
    }
  }, [buildParams]);

  useEffect(() => {
    void fetchLogs();
  }, [fetchLogs]);

  function handleFilter(e: React.FormEvent) {
    e.preventDefault();
    setPage(0);
    void fetchLogs();
  }

  const totalPages =
    state.phase === 'done' ? Math.ceil(state.data.total / PAGE_SIZE) : 0;

  return (
    <article>
      <h1>Audit log</h1>

      {/* ------------------------------------------------------------------ */}
      {/* Filter form                                                         */}
      {/* ------------------------------------------------------------------ */}
      <form onSubmit={handleFilter} aria-label="Filter audit log">
        <div className="filter-row">
          <div className="filter-field">
            <label htmlFor="audit-entity">Entity</label>
            <input
              id="audit-entity"
              type="text"
              ref={entityRef}
              autoComplete="off"
              placeholder="e.g. cluster"
            />
          </div>
          <div className="filter-field">
            <label htmlFor="audit-entity-id">Entity ID</label>
            <input
              id="audit-entity-id"
              type="text"
              ref={entityIdRef}
              autoComplete="off"
              placeholder="UUID or string"
            />
          </div>
          <div className="filter-field">
            <label htmlFor="audit-action">Action</label>
            <input
              id="audit-action"
              type="text"
              ref={actionRef}
              autoComplete="off"
              placeholder="e.g. review.submit"
            />
          </div>
          <div className="filter-field">
            <label htmlFor="audit-actor-id">Actor ID</label>
            <input
              id="audit-actor-id"
              type="text"
              ref={actorIdRef}
              autoComplete="off"
              placeholder="UUID"
            />
          </div>
          <div className="filter-field">
            <label htmlFor="audit-date-from">From</label>
            <input id="audit-date-from" type="datetime-local" ref={dateFromRef} />
          </div>
          <div className="filter-field">
            <label htmlFor="audit-date-to">To</label>
            <input id="audit-date-to" type="datetime-local" ref={dateToRef} />
          </div>
          <button type="submit" className="btn">
            Apply filters
          </button>
        </div>
      </form>

      {/* ------------------------------------------------------------------ */}
      {/* States                                                              */}
      {/* ------------------------------------------------------------------ */}
      {state.phase === 'loading' && (
        <p aria-busy="true" aria-live="polite">
          Loading audit log…
        </p>
      )}

      {state.phase === 'error' && (
        <p role="alert" className="error-banner">
          {state.message}
        </p>
      )}

      {state.phase === 'done' && state.data.items.length === 0 && (
        <p>No audit log entries match the current filters.</p>
      )}

      {state.phase === 'done' && state.data.items.length > 0 && (
        <>
          <p>
            Showing {state.data.offset + 1}–
            {Math.min(state.data.offset + state.data.items.length, state.data.total)} of{' '}
            {state.data.total} entries
          </p>
          <div style={{ overflowX: 'auto' }}>
            <table aria-label="Audit log entries">
              <thead>
                <tr>
                  <th scope="col">Timestamp</th>
                  <th scope="col">Action</th>
                  <th scope="col">Entity</th>
                  <th scope="col">Entity ID</th>
                  <th scope="col">Actor ID</th>
                  <th scope="col">Input hash</th>
                  <th scope="col">Snapshot</th>
                </tr>
              </thead>
              <tbody>
                {state.data.items.map((row: AuditLogItem) => (
                  <tr key={row.id}>
                    <td>
                      <time dateTime={row.timestamp}>{formatTimestamp(row.timestamp)}</time>
                    </td>
                    <td>{row.action}</td>
                    <td>{row.entity}</td>
                    <td>
                      <code>{row.entity_id}</code>
                    </td>
                    <td>
                      {row.actor_id ? (
                        <code>{row.actor_id}</code>
                      ) : (
                        <span aria-label="No actor">—</span>
                      )}
                    </td>
                    <td>
                      {row.input_hash ? (
                        <code title={row.input_hash}>{row.input_hash.slice(0, 8)}…</code>
                      ) : (
                        <span aria-label="No hash">—</span>
                      )}
                    </td>
                    <td>
                      <SnapshotCell snap={row.output_snapshot} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <nav aria-label="Audit log pagination">
              <button
                type="button"
                className="btn"
                disabled={page === 0}
                onClick={() => setPage(page - 1)}
              >
                Previous
              </button>
              <span>
                {' '}Page {page + 1} of {totalPages}{' '}
              </span>
              <button
                type="button"
                className="btn"
                disabled={page >= totalPages - 1}
                onClick={() => setPage(page + 1)}
              >
                Next
              </button>
            </nav>
          )}
        </>
      )}
    </article>
  );
}
