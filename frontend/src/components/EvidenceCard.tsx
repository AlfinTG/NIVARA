import type { EvidenceItem } from '../api/types';

export function EvidenceCard({ item }: { item: EvidenceItem }) {
  const langAttr = item.language === 'hi' || item.language === 'en' ? item.language : undefined;
  return (
    <article className="card">
      <div style={{ fontSize: '0.875rem', color: 'var(--color-text-secondary)', marginBottom: '0.5rem' }}>
        <span>Filed: {new Date(item.created_at).toLocaleDateString('en-IN')}</span>
        {' · '}
        <span>Status: {item.status}</span>
        {' · '}
        <span>Language: {item.language}</span>
        {item.ward ? ` · Ward: ${item.ward}` : ''}
      </div>
      <p lang={langAttr} style={{ margin: 0 }}>
        {item.text_redacted}
      </p>
    </article>
  );
}
