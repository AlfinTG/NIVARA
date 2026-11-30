import { useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { getRepeatIntensity } from '../api/geo';
import type { GeoCell } from '../api/types';

/**
 * Ward codes in this dataset are fictional (synthetic data).
 * No real geographic coordinates exist.
 * The view uses a shaded grid + identical data table instead of Leaflet.
 * See docs/04_software_architecture.md and docs/07_ui_ux_specification.md
 * for the rationale for this deviation.
 */

function intensityClass(rate: number | null): string {
  if (rate === null) return 'geo-cell-unknown';
  if (rate >= 0.5) return 'geo-cell-high';
  if (rate >= 0.25) return 'geo-cell-medium';
  return 'geo-cell-low';
}

function intensityLabel(rate: number | null): string {
  if (rate === null) return 'No data';
  if (rate >= 0.5) return 'High';
  if (rate >= 0.25) return 'Medium';
  return 'Low';
}

function formatRate(rate: number | null): string {
  if (rate === null) return '—';
  return `${(rate * 100).toFixed(1)}%`;
}

function areaKey(cell: GeoCell): string {
  return `${cell.district}|${cell.block ?? ''}|${cell.ward ?? ''}`;
}

function areaLabel(cell: GeoCell): string {
  const parts = [cell.district, cell.block, cell.ward].filter(Boolean);
  return parts.join(' › ');
}

interface GridCellProps {
  cell: GeoCell;
  selected: boolean;
  onSelect: (key: string) => void;
}

function GridCell({ cell, selected, onSelect }: GridCellProps) {
  const key = areaKey(cell);
  const label = areaLabel(cell);
  return (
    <button
      type="button"
      className={`geo-grid-cell ${intensityClass(cell.repeat_rate)} ${selected ? 'geo-cell-selected' : ''}`}
      aria-pressed={selected}
      aria-label={`${label}: ${cell.complaint_count} complaints, repeat rate ${formatRate(cell.repeat_rate)} (${intensityLabel(cell.repeat_rate)})`}
      onClick={() => onSelect(selected ? '' : key)}
    >
      <span className="geo-cell-count" aria-hidden="true">
        {cell.complaint_count}
      </span>
      <span className="geo-cell-ward" aria-hidden="true">
        {cell.ward ?? cell.block ?? cell.district}
      </span>
    </button>
  );
}

export function MapPage() {
  const [cells, setCells] = useState<GeoCell[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const selectedKey = searchParams.get('area') ?? '';

  useEffect(() => {
    setLoading(true);
    setError(null);
    getRepeatIntensity()
      .then((r) => setCells(r.cells))
      .catch(() => setError('Could not load map data. Please try again later.'))
      .finally(() => setLoading(false));
  }, []);

  // Group by district for the grid
  const byDistrict = useMemo(() => {
    if (!cells) return {};
    const groups: Record<string, GeoCell[]> = {};
    for (const cell of cells) {
      if (!groups[cell.district]) groups[cell.district] = [];
      groups[cell.district].push(cell);
    }
    return groups;
  }, [cells]);

  const displayedCells = useMemo(() => {
    if (!cells) return [];
    if (!selectedKey) return cells;
    return cells.filter((c) => areaKey(c) === selectedKey);
  }, [cells, selectedKey]);

  function handleSelectArea(key: string) {
    if (key) {
      setSearchParams({ area: key });
    } else {
      setSearchParams({});
    }
  }

  function handleFilterClusters() {
    if (selectedKey) {
      navigate(`/clusters?area=${encodeURIComponent(selectedKey)}`);
    } else {
      navigate('/clusters');
    }
  }

  return (
    <section aria-labelledby="map-heading">
      <h1 id="map-heading">Repeat intensity by area</h1>
      <p className="synthetic-note" aria-live="polite">
        All data is <strong>synthetic</strong> (demo only). Ward codes are fictional — no real
        coordinates exist. This view uses a grid and table instead of a geographic map.
      </p>

      {loading && (
        <p role="status" aria-live="polite">
          Loading map data…
        </p>
      )}

      {error && (
        <p role="alert" className="error-message">
          {error}
        </p>
      )}

      {!loading && !error && cells !== null && cells.length === 0 && (
        <p>No geographic data available yet.</p>
      )}

      {!loading && !error && cells !== null && cells.length > 0 && (
        <>
          {/* Legend */}
          <div className="geo-legend" aria-label="Colour legend for repeat intensity">
            <span className="geo-legend-item geo-cell-low">Low (&lt;25%)</span>
            <span className="geo-legend-item geo-cell-medium">Medium (25–49%)</span>
            <span className="geo-legend-item geo-cell-high">High (≥50%)</span>
            <span className="geo-legend-item geo-cell-unknown">No data</span>
          </div>

          {/* Selected area filter */}
          {selectedKey && (
            <div className="geo-filter-bar">
              <span>
                Showing: <strong>{selectedKey.replace(/\|/g, ' › ')}</strong>
              </span>
              <button
                type="button"
                className="btn"
                onClick={() => handleSelectArea('')}
              >
                Clear filter
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleFilterClusters}
              >
                View clusters for this area
              </button>
            </div>
          )}

          {/* Shaded grid grouped by district */}
          <div className="geo-grid-container" role="group" aria-label="Repeat intensity grid">
            {Object.entries(byDistrict).map(([district, districtCells]) => (
              <div key={district} className="geo-district-group">
                <h2 className="geo-district-heading">{district}</h2>
                <div className="geo-grid">
                  {districtCells.map((cell) => (
                    <GridCell
                      key={areaKey(cell)}
                      cell={cell}
                      selected={areaKey(cell) === selectedKey}
                      onSelect={handleSelectArea}
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>

          {/* Identical data table — text alternative for the grid */}
          <div className="table-wrapper" style={{ marginTop: '2rem' }}>
            <h2>Area data table</h2>
            <p id="map-table-desc" className="sr-only">
              This table contains the same data as the grid above.
            </p>
            <table aria-describedby="map-table-desc">
              <caption className="sr-only">
                Repeat intensity data by area (synthetic)
              </caption>
              <thead>
                <tr>
                  <th scope="col">District</th>
                  <th scope="col">Block</th>
                  <th scope="col">Ward</th>
                  <th scope="col">Complaints</th>
                  <th scope="col">Repeats</th>
                  <th scope="col">Repeat rate</th>
                  <th scope="col">Intensity</th>
                </tr>
              </thead>
              <tbody>
                {displayedCells.map((cell) => (
                  <tr
                    key={areaKey(cell)}
                    aria-selected={areaKey(cell) === selectedKey}
                  >
                    <td>{cell.district}</td>
                    <td>{cell.block ?? '—'}</td>
                    <td>{cell.ward ?? '—'}</td>
                    <td>{cell.complaint_count}</td>
                    <td>{cell.repeat_count}</td>
                    <td>{formatRate(cell.repeat_rate)}</td>
                    <td>{intensityLabel(cell.repeat_rate)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}
