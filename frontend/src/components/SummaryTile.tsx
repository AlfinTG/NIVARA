interface SummaryTileProps {
  label: string;
  value: number | string;
  definition: string;
}

export function SummaryTile({ label, value, definition }: SummaryTileProps) {
  return (
    <div className="summary-tile">
      <div className="field-group" style={{ marginBottom: 0 }}>
        <span style={{ fontWeight: 600 }}>{label}</span>
      </div>
      <div className="summary-value">{value}</div>
      <p className="summary-def">{definition}</p>
    </div>
  );
}
