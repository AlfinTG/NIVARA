import { useEffect, useState } from 'react';
import { getMetrics } from '../api/metrics';
import type { MetricItem } from '../api/types';

function formatValue(item: MetricItem): string {
  if (item.value === null) return '—';
  if (typeof item.value === 'string') return item.value;
  const v = item.value as number;
  // "Time to identify" is in days, not a 0–1 rate
  if (item.name.toLowerCase().includes('time')) {
    return `${v.toFixed(2)} days`;
  }
  // All other numeric metrics are rates in [0,1] — show as percentage
  return `${(v * 100).toFixed(1)}%`;
}

function CountNote({ item }: { item: MetricItem }) {
  if (item.numerator === null || item.denominator === null) return null;
  return (
    <span className="metric-count-note">
      {' '}({item.numerator} / {item.denominator})
    </span>
  );
}

export function MetricsPage() {
  const [metrics, setMetrics] = useState<MetricItem[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getMetrics()
      .then((r) => {
        setMetrics(r.metrics);
      })
      .catch(() => {
        setError('Could not load metrics. Please try again later.');
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  return (
    <section aria-labelledby="metrics-heading">
      <h1 id="metrics-heading">System metrics</h1>
      <p className="synthetic-note" aria-live="polite">
        All data on this page is <strong>synthetic</strong> (demo only).
      </p>

      {loading && (
        <p role="status" aria-live="polite">
          Loading metrics…
        </p>
      )}

      {error && (
        <p role="alert" className="error-message">
          {error}
        </p>
      )}

      {!loading && !error && metrics !== null && metrics.length === 0 && (
        <p>No metrics available yet.</p>
      )}

      {!loading && !error && metrics !== null && metrics.length > 0 && (
        <div className="table-wrapper">
          <table>
            <caption className="sr-only">System performance metrics (synthetic data)</caption>
            <thead>
              <tr>
                <th scope="col">Metric</th>
                <th scope="col">Formula</th>
                <th scope="col">Data window</th>
                <th scope="col">Value</th>
                <th scope="col">Note</th>
              </tr>
            </thead>
            <tbody>
              {metrics.map((item) => (
                <tr key={item.name}>
                  <td>{item.name}</td>
                  <td>
                    <code>{item.formula}</code>
                  </td>
                  <td>{item.data_window}</td>
                  <td>
                    {formatValue(item)}
                    <CountNote item={item} />
                  </td>
                  <td>{item.note ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
