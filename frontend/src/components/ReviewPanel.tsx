import { useState } from 'react';
import { ApiError } from '../api/client';
import { submitClusterReview } from '../api/clusters';
import {
  ROOT_CAUSE_LABELS,
  type ReviewDecision,
  type ReviewItem,
  type RootCauseCode,
  type UserRole,
} from '../api/types';

interface ReviewPanelProps {
  clusterId: string;
  userRole: UserRole;
  reviews: ReviewItem[];
  onReviewSubmitted: (review: ReviewItem) => void;
}

const ALL_CAUSE_CODES = Object.keys(ROOT_CAUSE_LABELS) as RootCauseCode[];

export function ReviewPanel({
  clusterId,
  userRole,
  reviews,
  onReviewSubmitted,
}: ReviewPanelProps) {
  const [decision, setDecision] = useState<ReviewDecision>('accepted');
  const [editedCode, setEditedCode] = useState<RootCauseCode>('INFRA_FAULT');
  const [note, setNote] = useState('');
  const [pending, setPending] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const canReview = userRole === 'officer' || userRole === 'supervisor';

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (pending || !canReview) return;

    setPending(true);
    setStatusMsg(null);
    setErrorMsg(null);
    try {
      const created = await submitClusterReview(clusterId, {
        decision,
        edited_code: decision === 'edited' ? editedCode : null,
        note: note.trim() ? note.trim() : null,
      });
      setNote('');
      setStatusMsg('Review saved.');
      onReviewSubmitted(created);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Could not save review. Please try again.');
      }
    } finally {
      setPending(false);
    }
  }

  return (
    <section aria-labelledby="review-heading" className="card">
      <h2 id="review-heading" style={{ marginTop: 0 }}>
        Officer review
      </h2>

      {!canReview ? (
        <div className="notice-box" role="note">
          <strong>No permission:</strong> Only an officer or supervisor can submit a review. Admin
          accounts are read-only here.
        </div>
      ) : (
        <form onSubmit={handleSubmit}>
          <fieldset style={{ border: '1px solid var(--color-border)', padding: '0.75rem', marginBottom: '1rem' }}>
            <legend style={{ fontWeight: 600 }}>Decision</legend>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem' }}>
              <label>
                <input
                  type="radio"
                  name="review-decision"
                  value="accepted"
                  checked={decision === 'accepted'}
                  onChange={() => setDecision('accepted')}
                />{' '}
                Accept
              </label>
              <label>
                <input
                  type="radio"
                  name="review-decision"
                  value="edited"
                  checked={decision === 'edited'}
                  onChange={() => setDecision('edited')}
                />{' '}
                Edit cause
              </label>
              <label>
                <input
                  type="radio"
                  name="review-decision"
                  value="rejected"
                  checked={decision === 'rejected'}
                  onChange={() => setDecision('rejected')}
                />{' '}
                Reject
              </label>
            </div>
          </fieldset>

          <div className="field-group">
            <label htmlFor="edited-cause-select">Replacement root cause</label>
            <select
              id="edited-cause-select"
              value={editedCode}
              disabled={decision !== 'edited'}
              required={decision === 'edited'}
              onChange={(e) => setEditedCode(e.target.value as RootCauseCode)}
            >
              {ALL_CAUSE_CODES.map((code) => (
                <option key={code} value={code}>
                  {ROOT_CAUSE_LABELS[code]} ({code})
                </option>
              ))}
            </select>
          </div>

          <div className="field-group">
            <label htmlFor="review-note">Review note (optional)</label>
            <textarea
              id="review-note"
              rows={3}
              maxLength={500}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              aria-describedby="review-note-counter"
            />
            <span id="review-note-counter" className="summary-def">
              {note.length} / 500 characters
            </span>
          </div>

          <div aria-live="polite" style={{ marginBottom: '0.75rem' }}>
            {statusMsg && <p className="success-box">{statusMsg}</p>}
            {errorMsg && (
              <p className="error-banner" role="alert">
                {errorMsg}
              </p>
            )}
          </div>

          <button type="submit" className="btn btn-primary" disabled={pending}>
            {pending ? 'Submitting...' : 'Submit review'}
          </button>
        </form>
      )}

      <h3>Review history</h3>
      {reviews.length === 0 ? (
        <p className="summary-def">No reviews recorded yet.</p>
      ) : (
        <ul style={{ paddingLeft: '1.25rem', margin: 0 }}>
          {reviews.map((rev, idx) => (
            <li key={`${rev.created_at}-${idx}`} style={{ marginBottom: '0.5rem' }}>
              <strong>{rev.decision}</strong>
              {rev.edited_code ? ` (${ROOT_CAUSE_LABELS[rev.edited_code] ?? rev.edited_code})` : ''}
              {' — '}
              <span>{rev.reviewer_role}</span>
              {' on '}
              <span>{new Date(rev.created_at).toLocaleDateString('en-IN')}</span>
              {rev.note ? `: ${rev.note}` : ''}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
