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
    const out: { next: InterventionStatus; label: string }[] = [{ next: 'in_progress', label: 'Start' }];
    if (role === 'supervisor') out.push({ next: 'dropped', label: 'Drop' });
    return out;
  }
  if (status === 'in_progress') {
    const out: { next: InterventionStatus; label: string }[] = [{ next: 'done', label: 'Mark done' }];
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

  return (
    <article className="cluster-row-card" style={{ marginBottom: '0.75rem' }}>
      <div style={{ fontSize: '0.875rem', color: 'var(--color-text-secondary)' }}>
        <Link to={`/clusters/${item.cluster_id}`}>{item.cluster_label}</Link>
      </div>
      <p style={{ margin: 0, fontWeight: 600 }}>{item.action_text}</p>
      <div style={{ fontSize: '0.875rem' }}>
        <span>Owner: {item.owner_role}</span>
        {item.due_date ? ` · Due: ${item.due_date}` : ''}
        {` · Created by: ${item.creator_role}`}
      </div>

      {item.measurement_note === 'baseline_only_pending_data' && (
        <p className="notice-box" style={{ margin: 0, fontSize: '0.875rem' }}>
          Baseline recorded: {formatRate(item.baseline_repeat_rate, item.baseline_window_count)}. No
          after value yet: the follow-up window is not covered by the data.
        </p>
      )}

      {item.status === 'done' && (
        <div className="card" style={{ margin: 0, padding: '0.5rem', fontSize: '0.875rem' }}>
          <div>
            Baseline repeat rate: {formatRate(item.baseline_repeat_rate, item.baseline_window_count)}
          </div>
          <div>
            Post repeat rate: {formatRate(item.post_repeat_rate, item.post_window_count)}
          </div>
          <p className="summary-def" style={{ marginTop: '0.25rem' }}>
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
