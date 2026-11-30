import { useCallback, useEffect, useState } from 'react';
import { ApiError } from '../api/client';
import {
  createIntervention,
  getSuggestedActions,
  listInterventions,
} from '../api/interventions';
import type {
  ActionTemplate,
  InterventionItem,
  SuggestedActionsResponse,
  UserRole,
} from '../api/types';
import { ErrorBanner } from './ErrorBanner';
import { InterventionCard } from './InterventionCard';

interface SuggestedActionsPanelProps {
  clusterId: string;
  userRole: UserRole;
  reviewDecisionKey: string;
}

function defaultDueDate(daysAhead: number): string {
  const dt = new Date();
  dt.setUTCDate(dt.getUTCDate() + daysAhead);
  return dt.toISOString().slice(0, 10);
}

export function SuggestedActionsPanel({
  clusterId,
  userRole,
  reviewDecisionKey,
}: SuggestedActionsPanelProps) {
  const canCreate = userRole === 'officer' || userRole === 'supervisor';

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<SuggestedActionsResponse | null>(null);
  const [interventions, setInterventions] = useState<InterventionItem[]>([]);

  const [selectedTemplateId, setSelectedTemplateId] = useState<string | null>(null);
  const [actionText, setActionText] = useState('');
  const [ownerRole, setOwnerRole] = useState('');
  const [dueDate, setDueDate] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [formSuccess, setFormSuccess] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [intRes, sugRes] = await Promise.all([
        listInterventions({ cluster_id: clusterId, limit: 50 }),
        canCreate ? getSuggestedActions(clusterId) : Promise.resolve(null),
      ]);
      setInterventions(intRes.items);
      setSuggestions(sugRes);
    } catch {
      setError('Could not load suggested actions or interventions.');
    } finally {
      setLoading(false);
    }
  }, [canCreate, clusterId]);

  useEffect(() => {
    void loadData();
  }, [loadData, reviewDecisionKey]);

  function openTemplate(tmpl: ActionTemplate) {
    setSelectedTemplateId(tmpl.template_id);
    setActionText(tmpl.action_text);
    setOwnerRole(tmpl.owner_role);
    setDueDate(defaultDueDate(tmpl.suggested_due_days));
    setFormError(null);
    setFormSuccess(null);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (submitting || !canCreate) return;
    if (!actionText.trim() || !ownerRole.trim()) {
      setFormError('Action text and owner role are required.');
      return;
    }

    setSubmitting(true);
    setFormError(null);
    setFormSuccess(null);
    try {
      const created = await createIntervention({
        cluster_id: clusterId,
        action_text: actionText.trim(),
        owner_role: ownerRole.trim(),
        due_date: dueDate || null,
        template_id: selectedTemplateId,
      });
      setInterventions((prev) => [created, ...prev]);
      setSelectedTemplateId(null);
      setFormSuccess('Intervention created as proposed.');
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError('Could not create intervention. Please try again.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section aria-labelledby="suggested-actions-heading" className="card">
      <h2 id="suggested-actions-heading" style={{ marginTop: 0 }}>
        Suggested actions
      </h2>

      {!canCreate ? (
        <div className="notice-box" role="note">
          <strong>No permission:</strong> Only an officer or supervisor can create interventions.
        </div>
      ) : loading ? (
        <div aria-busy="true" aria-live="polite">
          <div className="skeleton-box" style={{ width: '80%' }} />
        </div>
      ) : error ? (
        <ErrorBanner message={error} onRetry={() => void loadData()} />
      ) : (
        <>
          {suggestions && (
            <div>
              <p className="summary-def" style={{ marginBottom: '0.75rem' }}>
                Templates for {suggestions.effective_root_cause_code} ({suggestions.cause_origin.replace('_', ' ')}):
              </p>
              <ul className="cluster-list" style={{ marginBottom: '1rem' }}>
                {suggestions.templates.map((t) => (
                  <li key={t.template_id} className="cluster-row-card">
                    <p style={{ margin: 0 }}>{t.action_text}</p>
                    <div className="summary-def">
                      Owner: {t.owner_role} · Suggested due: {t.suggested_due_days} days
                    </div>
                    <div>
                      <button
                        type="button"
                        className="btn"
                        onClick={() => openTemplate(t)}
                      >
                        Use this template
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {selectedTemplateId !== null && (
            <form
              onSubmit={handleSubmit}
              className="card"
              aria-describedby={formError ? 'intervention-form-error' : undefined}
            >
              <h3 style={{ marginTop: 0 }}>Create preventive intervention</h3>
              <div className="field-group">
                <label htmlFor="intervention-action-text">Action text</label>
                <textarea
                  id="intervention-action-text"
                  rows={3}
                  maxLength={1000}
                  required
                  value={actionText}
                  onChange={(e) => setActionText(e.target.value)}
                />
              </div>
              <div className="field-group">
                <label htmlFor="intervention-owner-role">Owner role</label>
                <input
                  id="intervention-owner-role"
                  type="text"
                  maxLength={100}
                  required
                  value={ownerRole}
                  onChange={(e) => setOwnerRole(e.target.value)}
                />
              </div>
              <div className="field-group">
                <label htmlFor="intervention-due-date">Due date (optional)</label>
                <input
                  id="intervention-due-date"
                  type="date"
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                />
              </div>
              {formError && (
                <p id="intervention-form-error" className="error-banner" role="alert">
                  {formError}
                </p>
              )}
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting ? 'Creating...' : 'Create intervention'}
                </button>
                <button
                  type="button"
                  className="btn"
                  onClick={() => setSelectedTemplateId(null)}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </>
      )}

      <div aria-live="polite">
        {formSuccess && <p className="success-box">{formSuccess}</p>}
      </div>

      <h3>Cluster interventions ({interventions.length})</h3>
      {interventions.length === 0 ? (
        <p className="summary-def">No interventions created for this cluster yet.</p>
      ) : (
        interventions.map((inv) => (
          <InterventionCard
            key={inv.id}
            item={inv}
            userRole={userRole}
            pending={false}
            showActions={false}
            onMove={() => undefined}
          />
        ))
      )}
    </section>
  );
}
