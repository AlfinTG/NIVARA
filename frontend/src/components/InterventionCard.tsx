import { Link } from 'react-router-dom';
import type { InterventionItem, InterventionStatus, UserRole } from '../api/types';

interface InterventionCardProps {
  item: InterventionItem;
  userRole: UserRole;
  pending: boolean;
  showActions?: boolean;
  onMove: (id: string, nextStatus: InterventionStatus) => void;
}

function getValidTransitions(
  status: InterventionStatus,
  role: UserRole
): { next: InterventionStatus; label: string }[] {
  if (role === 'admin') return [];
  if (status === 'proposed') {
    const out: { next: InterventionStatus; label: string }[] = [];
    if (role === 'supervisor') out.push({ next: 'accepted', label: 'Accept' });
    out.push({ next: 'dropped', label: 'Drop' });
    return out;
  }
  if (status === 'accepted') {
    const out: { next: InterventionStatus; label: string }[] = [
      { next: 'in_progress', label: 'Start' },
    ];
    if (role === 'supervisor') out.push({ next: 'dropped', label: 'Drop' });
    return out;
  }
  if (status === 'in_progress') {
    const out: { next: InterventionStatus; label: string }[] = [
      { next: 'done', label: 'Mark done' },
    ];
    if (role === 'supervisor') out.push({ next: 'dropped', label: 'Drop' });
    return out;
  }
  return [];
}

function formatRate(rate: number | null, count: number | null): string {
  if (rate === null || count === null) return 'Not available';
  return `${Math.round(rate * 100)}% (n=${count})`;
}

export function InterventionCard({
  item,
  userRole,
  pending,
  showActions = true,
  onMove,
}: InterventionCardProps) {
  const transitions = showActions ? getValidTransitions(item.status, userRole) : [];
  const shortClusterId = item.cluster_id.slice(0, 8).toUpperCase();

  return (
    <article
      className="cluster-row-card"
      style={{ marginBottom: '0.75rem', padding: '0.9rem', borderLeftWidth: '3px' }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
        <span className="badge" style={{ fontSize: '0.7rem' }}>
          #CL-{shortClusterId}
        </span>
        <span style={{ fontSize: '0.75rem', color: 'var(--color-text-secondary)' }}>
          {item.status.replace('_', ' ')}
        </span>
      </div>

      <div style={{ fontSize: '0.8rem', color: 'var(--color-primary)', fontWeight: 600 }}>
        <Link to={`/clusters/${item.cluster_id}`}>{item.cluster_label}</Link>
      </div>

      <p style={{ margin: 0, fontWeight: 700, fontSize: '0.9375rem', lineHeight: 1.35 }}>
        {item.action_text}
      </p>

      <div className="intervention-meta-box">
        <div className="intervention-meta-row">
          <span>Owner role:</span>
          <strong style={{ color: 'var(--color-text-primary)' }}>{item.owner_role}</strong>
        </div>
        <div className="intervention-meta-row">
          <span>Created by:</span>
          <strong style={{ color: 'var(--color-text-primary)' }}>{item.creator_role}</strong>
        </div>
        {item.due_date && (
          <div className="intervention-meta-row">
            <span>Due date:</span>
            <strong style={{ color: 'var(--color-secondary)' }}>{item.due_date}</strong>
          </div>
        )}
      </div>

      {item.measurement_note === 'baseline_only_pending_data' && (
        <p className="notice-box" style={{ margin: 0, fontSize: '0.8125rem' }}>
          Baseline recorded: {formatRate(item.baseline_repeat_rate, item.baseline_window_count)}. No
          after value yet: the follow-up window is not covered by the data.
        </p>
      )}

      {item.status === 'done' && (
        <div className="card" style={{ margin: 0, padding: '0.6rem', fontSize: '0.8125rem' }}>
          <div>
            Baseline repeat rate: {formatRate(item.baseline_repeat_rate, item.baseline_window_count)}
          </div>
          <div>
            Post repeat rate: {formatRate(item.post_repeat_rate, item.post_window_count)}
          </div>
          <p className="summary-def" style={{ marginTop: '0.25rem', fontSize: '0.75rem' }}>
            This shows association, not proof that the action caused the change.
          </p>
        </div>
      )}

      {transitions.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
          {transitions.map((t) => (
            <button
              key={t.next}
              type="button"
              className={t.next === 'dropped' ? 'btn' : 'btn btn-primary'}
              style={{ minHeight: '34px', padding: '0.35rem 0.75rem', fontSize: '0.8125rem' }}
              disabled={pending}
              onClick={() => onMove(item.id, t.next)}
            >
              {t.label}
            </button>
          ))}
        </div>
      )}
    </article>
  );
}
