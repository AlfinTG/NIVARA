import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ApiError } from '../api/client';
import { getClusterDetail, listClusterEvidence } from '../api/clusters';
import type { ClusterDetail, EvidenceItem, ReviewItem } from '../api/types';
import { useAuth } from '../auth/AuthContext';
import { formatClusterArea } from '../components/ClusterRow';
import { ConfidenceBadge } from '../components/ConfidenceBadge';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';
import { EvidenceCard } from '../components/EvidenceCard';
import { ReviewPanel } from '../components/ReviewPanel';
import { SignalMeter } from '../components/SignalMeter';
import { SuggestedActionsPanel } from '../components/SuggestedActionsPanel';
import { Timeline } from '../components/Timeline';

const EVIDENCE_PAGE_SIZE = 10;

export function ClusterDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<ClusterDetail | null>(null);

  const [evidenceLoading, setEvidenceLoading] = useState(true);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [evidenceItems, setEvidenceItems] = useState<EvidenceItem[]>([]);
  const [evidenceOffset, setEvidenceOffset] = useState(0);

  const loadDetail = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const res = await getClusterDetail(id);
      setDetail(res);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setError('Cluster not found in your scope.');
      } else {
        setError('Could not load cluster details. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  }, [id]);

  const loadEvidence = useCallback(
    async (nextOffset: number) => {
      if (!id) return;
      setEvidenceLoading(true);
      setEvidenceError(null);
      try {
        const res = await listClusterEvidence(id, {
          limit: EVIDENCE_PAGE_SIZE,
          offset: nextOffset,
        });
        setEvidenceItems(res.items);
      } catch {
        setEvidenceError('Could not load cited complaints.');
      } finally {
        setEvidenceLoading(false);
      }
    },
    [id]
  );

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  useEffect(() => {
    void loadEvidence(evidenceOffset);
  }, [loadEvidence, evidenceOffset]);

  useEffect(() => {
    if (!loading) {
      const h1 = document.querySelector('main h1');
      if (h1 instanceof HTMLElement) {
        h1.focus();
      }
    }
  }, [loading, detail?.id]);

  function handleReviewSubmitted(review: ReviewItem) {
    setDetail((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        status: prev.status === 'new' ? 'reviewed' : prev.status,
        latest_review_decision: review.decision,
        reviews: [review, ...prev.reviews],
      };
    });
  }

  if (loading) {
    return (
      <div>
        <h1 tabIndex={-1}>Cluster detail</h1>
        <div aria-busy="true" aria-live="polite">
          <div className="skeleton-box" style={{ width: '70%' }} />
          <div className="skeleton-box" style={{ width: '90%' }} />
          <div className="skeleton-box" style={{ width: '80%' }} />
        </div>
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div>
        <h1 tabIndex={-1}>Cluster detail</h1>
        <ErrorBanner message={error || 'Cluster unavailable.'} onRetry={() => void loadDetail()} />
        <p>
          <Link to="/clusters">Back to clusters</Link>
        </p>
      </div>
    );
  }

  return (
    <div>
      <p style={{ marginTop: 0 }}>
        <Link to="/clusters">Back to clusters</Link>
      </p>
      <h1 tabIndex={-1}>
        {detail.department} — {detail.category}
      </h1>
      <p className="summary-def" style={{ marginBottom: '1rem' }}>
        Area: {formatClusterArea(detail)} · Size: {detail.size} complaints · Span:{' '}
        {new Date(detail.first_seen).toLocaleDateString('en-IN')} to{' '}
        {new Date(detail.last_seen).toLocaleDateString('en-IN')} · Status: {detail.status}
      </p>

      <section aria-labelledby="signals-heading" className="card">
        <h2 id="signals-heading" style={{ marginTop: 0 }}>
          Recurrence signals
        </h2>
        <SignalMeter
          label="Repeat rate"
          rate={detail.repeat_rate}
          meaning="Share of complaints filed within the repeat window after an earlier closure."
        />
        <SignalMeter
          label="Reopen rate"
          rate={detail.reopen_rate}
          meaning="Share of complaints that were reopened at least once."
        />
        <SignalMeter
          label="Closed but returned rate"
          rate={detail.fast_close_return_rate}
          meaning="Share of closed complaints that closed rapidly and were followed by a return."
        />
      </section>

      <section aria-labelledby="hypothesis-heading" className="card">
        <h2 id="hypothesis-heading" style={{ marginTop: 0 }}>
          Root-cause hypothesis
        </h2>
        <p style={{ fontWeight: 600, marginBottom: '0.5rem' }}>Hypothesis, not a finding</p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.75rem' }}>
          <span className="badge">
            {detail.root_cause_label} ({detail.root_cause_code})
          </span>
          <ConfidenceBadge confidence={detail.confidence} lowConfidence={detail.low_confidence} />
        </div>
        <p>{detail.summary}</p>
        <p className="summary-def">{detail.root_cause_description}</p>
        {detail.source === 'rules' && (
          <p className="notice-box" role="note" style={{ marginTop: '0.75rem', marginBottom: 0 }}>
            This suggestion came from deterministic rules, not an AI model.
          </p>
        )}
      </section>

      <section aria-labelledby="evidence-heading" className="card">
        <h2 id="evidence-heading" style={{ marginTop: 0 }}>
          Cited evidence complaints
        </h2>
        {detail.evidence_visible < detail.evidence_total && (
          <p className="notice-box" role="note">
            {detail.evidence_visible} of {detail.evidence_total} cited complaints shown; the rest
            are outside your district.
          </p>
        )}
        {evidenceLoading ? (
          <div aria-busy="true" aria-live="polite">
            <div className="skeleton-box" style={{ width: '95%' }} />
            <div className="skeleton-box" style={{ width: '85%' }} />
          </div>
        ) : evidenceError ? (
          <ErrorBanner
            message={evidenceError}
            onRetry={() => void loadEvidence(evidenceOffset)}
          />
        ) : evidenceItems.length === 0 ? (
          <EmptyState
            title="No cited complaints visible"
            message="No cited complaints are visible in your district scope for this cluster."
          />
        ) : (
          <>
            {evidenceItems.map((ev) => (
              <EvidenceCard key={ev.id} item={ev} />
            ))}
            {detail.evidence_visible > EVIDENCE_PAGE_SIZE && (
              <div className="pagination-bar">
                <button
                  type="button"
                  className="btn"
                  disabled={evidenceOffset === 0}
                  onClick={() => setEvidenceOffset((o) => Math.max(0, o - EVIDENCE_PAGE_SIZE))}
                >
                  Previous evidence
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={evidenceOffset + EVIDENCE_PAGE_SIZE >= detail.evidence_visible}
                  onClick={() => setEvidenceOffset((o) => o + EVIDENCE_PAGE_SIZE)}
                >
                  Next evidence
                </button>
              </div>
            )}
          </>
        )}
      </section>

      <section aria-labelledby="timeline-heading" className="card">
        <h2 id="timeline-heading" style={{ marginTop: 0 }}>
          Complaint timeline
        </h2>
        <Timeline points={detail.timeline} truncated={detail.timeline_truncated} />
      </section>

      {user && (
        <>
          <ReviewPanel
            clusterId={detail.id}
            userRole={user.role}
            reviews={detail.reviews}
            onReviewSubmitted={handleReviewSubmitted}
          />
          <SuggestedActionsPanel
            clusterId={detail.id}
            userRole={user.role}
            reviewDecisionKey={`${detail.latest_review_decision ?? ''}-${detail.reviews.length}`}
          />
        </>
      )}
    </div>
  );
}
