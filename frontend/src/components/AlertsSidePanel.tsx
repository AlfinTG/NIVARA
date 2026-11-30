import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { listAlerts } from '../api/alerts';
import type { AlertItem, AlertSeverity } from '../api/types';
import { ALERT_SEVERITY_ICONS, ALERT_TYPE_LABELS } from '../api/types';

function severityLabel(sev: AlertSeverity): string {
  const map: Record<AlertSeverity, string> = { low: 'Low', medium: 'Medium', high: 'High' };
  return map[sev] ?? sev;
}

export function AlertsSidePanel() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [unackedCount, setUnackedCount] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listAlerts({ limit: 5, offset: 0 });
      setAlerts(data.items);
      setUnackedCount(data.items.filter((a) => !a.acknowledged).length);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to load alerts.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <section aria-labelledby="alerts-panel-heading">
      <h2 id="alerts-panel-heading">
        Recent alerts{unackedCount > 0 ? ` (${unackedCount} unacknowledged)` : ''}
      </h2>

      {loading && (
        <p aria-busy="true" aria-live="polite">
          Loading…
        </p>
      )}

      {error && (
        <p role="alert" className="error-banner">
          {error}
        </p>
      )}

      {!loading && !error && alerts.length === 0 && <p>No alerts in your scope.</p>}

      {!loading && !error && alerts.length > 0 && (
        <ul>
          {alerts.map((a) => (
            <li key={a.id}>
              <span aria-label={`Severity: ${severityLabel(a.severity)}`}>
                {ALERT_SEVERITY_ICONS[a.severity]}
              </span>{' '}
              <strong>{ALERT_TYPE_LABELS[a.type] ?? a.type}</strong>{' '}
              {a.acknowledged && <em>(acknowledged)</em>}{' '}
              <Link to={`/clusters/${a.cluster_id}`}>cluster</Link>
            </li>
          ))}
        </ul>
      )}

      <p>
        <Link to="/alerts">View all alerts</Link>
      </p>
    </section>
  );
}
