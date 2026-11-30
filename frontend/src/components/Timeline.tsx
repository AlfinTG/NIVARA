import type { TimelinePoint } from '../api/types';

interface TimelineProps {
  points: TimelinePoint[];
  truncated: boolean;
}

export function Timeline({ points, truncated }: TimelineProps) {
  if (points.length === 0) {
    return <p>No timeline events visible in your scope.</p>;
  }

  return (
    <div>
      {truncated && (
        <p className="notice-box" role="status">
          Showing the 500 most recent complaints in the timeline.
        </p>
      )}
      <svg
        width="100%"
        height="36"
        viewBox="0 0 400 36"
        aria-hidden="true"
        style={{ display: 'block', marginBottom: '0.75rem' }}
      >
        <line x1="10" y1="18" x2="390" y2="18" stroke="#cbd5e1" strokeWidth="2" />
        {points.slice(0, 40).map((pt, idx) => {
          const x = 10 + (idx / Math.max(1, Math.min(points.length, 40) - 1)) * 380;
          return (
            <circle
              key={`${pt.created_at}-${idx}`}
              cx={x}
              cy={18}
              r={pt.is_repeat ? 5 : 3.5}
              fill={pt.is_repeat ? '#b45309' : '#1d4ed8'}
            />
          );
        })}
      </svg>
      <table className="data-table">
        <thead>
          <tr>
            <th scope="col">Filed</th>
            <th scope="col">Closed</th>
            <th scope="col">Status</th>
            <th scope="col">Pattern</th>
          </tr>
        </thead>
        <tbody>
          {points.map((pt, idx) => (
            <tr key={`${pt.created_at}-${idx}`}>
              <td>{new Date(pt.created_at).toLocaleDateString('en-IN')}</td>
              <td>{pt.closed_at ? new Date(pt.closed_at).toLocaleDateString('en-IN') : 'Open'}</td>
              <td>{pt.status}</td>
              <td>{pt.is_repeat ? 'Filed again after a closure' : 'Initial or non-repeat'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
