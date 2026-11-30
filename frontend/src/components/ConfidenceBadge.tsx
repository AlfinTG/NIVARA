interface ConfidenceBadgeProps {
  confidence: number;
  lowConfidence: boolean;
}

export function ConfidenceBadge({ confidence, lowConfidence }: ConfidenceBadgeProps) {
  const pct = Math.round(confidence * 100);
  if (lowConfidence) {
    return (
      <span className="badge badge-warn">
        <span aria-hidden="true">!</span>
        <span>{pct}% confidence (weak hypothesis, needs review)</span>
      </span>
    );
  }
  return (
    <span className="badge badge-ok">
      <span aria-hidden="true">*</span>
      <span>{pct}% confidence</span>
    </span>
  );
}
