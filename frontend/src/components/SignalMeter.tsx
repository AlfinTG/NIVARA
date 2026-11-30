interface SignalMeterProps {
  label: string;
  rate: number;
  meaning: string;
}

export function SignalMeter({ label, rate, meaning }: SignalMeterProps) {
  const pct = Math.max(0, Math.min(100, Math.round(rate * 100)));
  return (
    <div className="meter-row">
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem' }}>
        <strong>{label}</strong>
        <span>{pct}%</span>
      </div>
      <div className="meter-track" aria-hidden="true">
        <div className="meter-fill" style={{ width: `${pct}%` }} />
      </div>
      <p className="summary-def">{meaning}</p>
    </div>
  );
}
