interface EmptyStateProps {
  title: string;
  message: string;
  nextStep?: string;
}

export function EmptyState({ title, message, nextStep }: EmptyStateProps) {
  return (
    <section className="state-card" aria-label={title}>
      <h2 style={{ marginTop: 0 }}>{title}</h2>
      <p>{message}</p>
      {nextStep && <p className="summary-def">{nextStep}</p>}
    </section>
  );
}
