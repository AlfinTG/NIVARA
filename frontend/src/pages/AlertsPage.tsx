import { useCallback, useEffect, useReducer } from 'react';
import { Link } from 'react-router-dom';
import { acknowledgeAlert, listAlerts } from '../api/alerts';
import type { AlertItem, AlertListResponse, AlertSeverity, AlertType } from '../api/types';
import { ALERT_SEVERITY_ICONS, ALERT_TYPE_LABELS } from '../api/types';
import { useAuth } from '../auth/AuthContext';

// ---------------------------------------------------------------------------
// State machine
// ---------------------------------------------------------------------------

type State =
  | { phase: 'idle' }
  | { phase: 'loading' }
  | { phase: 'error'; message: string }
  | { phase: 'done'; data: AlertListResponse };

type Action =
  | { type: 'FETCH' }
  | { type: 'OK'; data: AlertListResponse }
  | { type: 'ERR'; message: string }
  | { type: 'ACK'; id: string };

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case 'FETCH':
      return { phase: 'loading' };
    case 'OK':
      return { phase: 'done', data: action.data };
    case 'ERR':
      return { phase: 'error', message: action.message };
    case 'ACK':
      if (state.phase !== 'done') return state;
      return {
        ...state,
        data: {
          ...state.data,
          items: state.data.items.map((it) =>
            it.id === action.id ? { ...it, acknowledged: true } : it
          ),
        },
      };
    default:
      return state;
  }
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

const PAGE_SIZE = 50;

function severityLabel(sev: AlertSeverity): string {
  const map: Record<AlertSeverity, string> = {
    low: 'Low',
    medium: 'Medium',
    high: 'High',
  };
  return map[sev] ?? sev;
}

function typeLabel(t: AlertType): string {
  return ALERT_TYPE_LABELS[t] ?? t;
}

function formatTs(ts: string): string {
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return ts;
  }
}

// ---------------------------------------------------------------------------
// Row component
// ---------------------------------------------------------------------------

interface AlertRowProps {
  alert: AlertItem;
  canAcknowledge: boolean;
  onAck: (id: string) => void;
}

function AlertRow({ alert, canAcknowledge, onAck }: AlertRowProps) {
  return (
    <tr>
      <td>
        <span aria-label={`Severity: ${severityLabel(alert.severity)}`}>
          {ALERT_SEVERITY_ICONS[alert.severity]}
        </span>{' '}
        <span>{severityLabel(alert.severity)}</span>
      </td>
      <td>{typeLabel(alert.type)}</td>
      <td>
        <Link to={`/clusters/${alert.cluster_id}`}>View cluster</Link>
      </td>
      <td>
        <time dateTime={alert.created_at}>{formatTs(alert.created_at)}</time>
      </td>
      <td>
        {alert.acknowledged ? (
          <span>Acknowledged</span>
        ) : canAcknowledge ? (
          <button
            type="button"
            className="btn"
            onClick={() => onAck(alert.id)}
            aria-label={`Acknowledge ${typeLabel(alert.type)} alert from ${formatTs(alert.created_at)}`}
          >
            Acknowledge
          </button>
        ) : (
          <span aria-label="No action">—</span>
        )}
      </td>
    </tr>
  );
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------

export function AlertsPage() {
  const { user } = useAuth();
  const canAcknowledge = user?.role === 'officer' || user?.role === 'supervisor';

  const [state, dispatch] = useReducer(reducer, { phase: 'idle' });
  const [page, setPage] = useReducer((_: number, n: number) => n, 0);

  const fetchAlerts = useCallback(async () => {
    dispatch({ type: 'FETCH' });
    try {
      const data = await listAlerts({ limit: PAGE_SIZE, offset: page * PAGE_SIZE });
      dispatch({ type: 'OK', data });
    } catch (err: unknown) {
      dispatch({
        type: 'ERR',
        message: err instanceof Error ? err.message : 'Failed to load alerts.',
      });
    }
  }, [page]);

  useEffect(() => {
    void fetchAlerts();
  }, [fetchAlerts]);

  async function handleAck(id: string) {
    try {
      await acknowledgeAlert(id);
      dispatch({ type: 'ACK', id });
    } catch {
      // non-fatal: alert state stays unchanged
    }
  }

  const totalPages =
    state.phase === 'done' ? Math.ceil(state.data.total / PAGE_SIZE) : 0;

  return (
    <article>
      <h1>Alerts</h1>
      <p>
        Alerts are advisory signals. They indicate patterns that may warrant investigation but do not
        trigger automatic actions.
      </p>
      {user?.role === 'supervisor' && (
        <p>
          <em>
            Note: supervisor view shows all alerts across departments. Filtering by department is not
            yet available (users table has no department field).
          </em>
        </p>
      )}

      {state.phase === 'loading' && (
        <p aria-busy="true" aria-live="polite">
          Loading alerts…
        </p>
      )}

      {state.phase === 'error' && (
        <p role="alert" className="error-banner">
          {state.message}
        </p>
      )}

      {state.phase === 'done' && state.data.items.length === 0 && (
        <p>No alerts in your scope.</p>
      )}

      {state.phase === 'done' && state.data.items.length > 0 && (
        <>
          <p>
            Showing {state.data.offset + 1}–
            {Math.min(state.data.offset + state.data.items.length, state.data.total)} of{' '}
            {state.data.total} alerts
          </p>
          <div style={{ overflowX: 'auto' }}>
            <table aria-label="Alerts">
              <thead>
                <tr>
                  <th scope="col">Severity</th>
                  <th scope="col">Type</th>
                  <th scope="col">Cluster</th>
                  <th scope="col">Raised at</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {state.data.items.map((a: AlertItem) => (
                  <AlertRow
                    key={a.id}
                    alert={a}
                    canAcknowledge={canAcknowledge}
                    onAck={(id) => void handleAck(id)}
                  />
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <nav aria-label="Alerts pagination">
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
