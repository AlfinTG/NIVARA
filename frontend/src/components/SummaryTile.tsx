interface SummaryTileProps {
  label: string;
  bilingualLabel?: string;
  value: number | string;
  definition: string;
  iconText?: string;
}

export function SummaryTile({
  label,
  bilingualLabel,
  value,
  definition,
  iconText,
}: SummaryTileProps) {
  return (
    <div className="summary-tile">
      <div className="summary-tile-top">
        <div>
          <div className="summary-tile-label">{label}</div>
          {bilingualLabel && (
            <div style={{ fontSize: '0.75rem', color: 'var(--color-text-muted)', fontWeight: 600 }}>
              {bilingualLabel}
            </div>
          )}
        </div>
        {iconText && (
          <div className="summary-tile-icon" aria-hidden="true">
            {iconText}
          </div>
        )}
      </div>
      <div className="summary-value">{value}</div>
      <p className="summary-def">{definition}</p>
    </div>
  );
}
