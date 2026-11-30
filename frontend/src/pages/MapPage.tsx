import { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { getRepeatIntensity } from '../api/geo';
import type { GeoCell } from '../api/types';
import { EmptyState } from '../components/EmptyState';
import { ErrorBanner } from '../components/ErrorBanner';

/**
 * Ward codes in this dataset are fictional (synthetic data).
 * No real geographic coordinates exist.
 * The view uses a schematic tile map + identical data table instead of Leaflet.
 * See docs/04_software_architecture.md and docs/07_ui_ux_specification.md.
 */

type SortKey = 'district' | 'block' | 'ward' | 'complaint_count' | 'repeat_count' | 'repeat_rate';
type SortDir = 'asc' | 'desc';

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

function intensityIcon(rate: number | null): string {
  if (rate === null) return '—';
  if (rate >= 0.5) return '■';
  if (rate >= 0.25) return '▲';
  return '○';
}

function formatTileRate(rate: number | null): string {
  if (rate === null) return 'No data';
  return `${Math.round(rate * 100)}%`;
}

function formatTableRate(rate: number | null): string {
  if (rate === null) return '—';
  return `${Math.round(rate * 100)}%`;
}

function areaKey(cell: GeoCell): string {
  return `${cell.district}|${cell.block ?? ''}|${cell.ward ?? ''}`;
}

function tileAccessibleName(cell: GeoCell): string {
  const areaPart = cell.ward ? `Ward ${cell.ward}` : (cell.block ?? cell.district);
  const ratePart =
    cell.repeat_rate === null
      ? 'No data repeat rate'
      : `${Math.round(cell.repeat_rate * 100)} percent repeat rate`;
  return `${areaPart}, ${ratePart}, ${intensityLabel(cell.repeat_rate)}, ${cell.complaint_count} complaints`;
}

interface GridCellProps {
  cell: GeoCell;
  selected: boolean;
  onSelect: (key: string) => void;
}

function GridCell({ cell, selected, onSelect }: GridCellProps) {
  const key = areaKey(cell);
  const label = cell.ward ?? cell.block ?? cell.district;
  const level = intensityLabel(cell.repeat_rate);
  const icon = intensityIcon(cell.repeat_rate);

  return (
    <button
      type="button"
      className={`geo-grid-cell ${intensityClass(cell.repeat_rate)} ${selected ? 'geo-cell-selected' : ''}`}
      aria-pressed={selected}
      aria-label={tileAccessibleName(cell)}
      onClick={() => onSelect(selected ? '' : key)}
    >
      <span className="geo-cell-ward" aria-hidden="true">
        {label}
      </span>
      <span className="geo-cell-rate" aria-hidden="true">
        {formatTileRate(cell.repeat_rate)}
      </span>
      <span className="geo-cell-intensity" aria-hidden="true">
        {icon} {level}
      </span>
      <span className="geo-cell-count" aria-hidden="true">
        {cell.complaint_count} complaints
      </span>
    </button>
  );
}

export function MapPage() {
  const [cells, setCells] = useState<GeoCell[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sortKey, setSortKey] = useState<SortKey>('repeat_rate');
  const [sortDir, setSortDir] = useState<SortDir>('desc');
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const selectedKey = searchParams.get('area') ?? '';

  const loadMap = useCallback(() => {
    setLoading(true);
    setError(null);
    getRepeatIntensity()
      .then((r) => setCells(r.cells))
      .catch(() => setError('Could not load tile map data. Please try again.'))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadMap();
  }, [loadMap]);

  // Group by district, then by block row
  const byDistrictAndBlock = useMemo(() => {
    if (!cells) return [];
    const districtMap = new Map<string, Map<string, GeoCell[]>>();
    for (const cell of cells) {
      let blockMap = districtMap.get(cell.district);
      if (!blockMap) {
        blockMap = new Map<string, GeoCell[]>();
        districtMap.set(cell.district, blockMap);
      }
      const blockName = cell.block ? `Block ${cell.block}` : 'Block Unassigned';
      const list = blockMap.get(blockName) ?? [];
      list.push(cell);
      blockMap.set(blockName, list);
    }
    return Array.from(districtMap.entries()).map(([district, blockMap]) => ({
      district,
      blocks: Array.from(blockMap.entries()).map(([blockLabel, blockCells]) => ({
        blockLabel,
        cells: blockCells,
      })),
    }));
  }, [cells]);

  const hasMissingRates = useMemo(
    () => (cells ? cells.some((c) => c.repeat_rate === null) : false),
    [cells]
  );

  const displayedCells = useMemo(() => {
    if (!cells) return [];
    const filtered = selectedKey ? cells.filter((c) => areaKey(c) === selectedKey) : [...cells];
    filtered.sort((a, b) => {
      const dir = sortDir === 'asc' ? 1 : -1;
      if (sortKey === 'complaint_count' || sortKey === 'repeat_count') {
        return (a[sortKey] - b[sortKey]) * dir;
      }
      if (sortKey === 'repeat_rate') {
        const av = a.repeat_rate ?? -1;
        const bv = b.repeat_rate ?? -1;
        return (av - bv) * dir;
      }
      const as = (a[sortKey] ?? '').toLowerCase();
      const bs = (b[sortKey] ?? '').toLowerCase();
      return as.localeCompare(bs) * dir;
    });
    return filtered;
  }, [cells, selectedKey, sortKey, sortDir]);

  function handleSort(key: SortKey) {
    if (sortKey === key) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortKey(key);
      setSortDir(key === 'district' || key === 'block' || key === 'ward' ? 'asc' : 'desc');
    }
  }

  function ariaSortFor(key: SortKey): 'ascending' | 'descending' | 'none' {
    if (sortKey !== key) return 'none';
    return sortDir === 'asc' ? 'ascending' : 'descending';
  }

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
      <h1 id="map-heading" tabIndex={-1}>
        Repeat intensity by area
      </h1>
      <p className="summary-def" style={{ marginBottom: '1rem' }}>
        Each tile is shaded by repeat complaint rate; ward codes are fictional and do not represent
        a geographic map.
      </p>

      {loading && (
        <div role="status" aria-busy="true" aria-live="polite">
          <span className="sr-only">Loading tile map data…</span>
          <div className="skeleton-box" style={{ width: '65%' }} />
          <div className="skeleton-box" style={{ width: '90%' }} />
          <div className="skeleton-box" style={{ width: '80%' }} />
        </div>
      )}

      {error && <ErrorBanner message={error} onRetry={loadMap} />}

      {!loading && !error && cells !== null && cells.length === 0 && (
        <EmptyState
          title="No area data available"
          message="No area repeat-intensity records are available yet for your scope."
          nextStep="Upload complaint data and run the pipeline to populate the tile map."
        />
      )}

      {!loading && !error && cells !== null && cells.length > 0 && (
        <>
          {hasMissingRates && (
            <p className="notice-box" role="note">
              Partial data: some areas do not have enough closed complaints to compute a repeat
              rate yet (shown as No data).
            </p>
          )}

          {/* Legend */}
          <ul className="geo-legend" aria-label="Repeat intensity legend">
            <li className="geo-legend-item">
              <span className="geo-legend-swatch geo-cell-low" aria-hidden="true">
                ○
              </span>
              <span>Low (&lt;25%)</span>
            </li>
            <li className="geo-legend-item">
              <span className="geo-legend-swatch geo-cell-medium" aria-hidden="true">
                ▲
              </span>
              <span>Medium (25–49%)</span>
            </li>
            <li className="geo-legend-item">
              <span className="geo-legend-swatch geo-cell-high" aria-hidden="true">
                ■
              </span>
              <span>High (≥50%)</span>
            </li>
            <li className="geo-legend-item">
              <span className="geo-legend-swatch geo-cell-unknown" aria-hidden="true">
                —
              </span>
              <span>No data</span>
            </li>
          </ul>

          {/* Selected area filter */}
          {selectedKey && (
            <div className="geo-filter-bar" role="region" aria-label="Selected area filter">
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

          <div className="geo-layout">
            {/* Schematic tile map grouped by district and block */}
            <div className="geo-grid-container" role="region" aria-label="Schematic tile map">
              {byDistrictAndBlock.map(({ district, blocks }) => (
                <div key={district} className="geo-district-group">
                  <h2 className="geo-district-heading">{district}</h2>
                  {blocks.map(({ blockLabel, cells: blockCells }) => (
                    <div key={blockLabel} className="geo-block-row">
                      <h3 className="geo-block-label">{blockLabel}</h3>
                      <div className="geo-block-tiles">
                        {blockCells.map((cell) => (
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
              ))}
            </div>

            {/* Area data table beside tiles on wide screens, below on narrow */}
            <div className="table-wrapper card" style={{ marginBottom: 0 }}>
              <h2 style={{ marginTop: 0 }}>Area data table</h2>
              <p id="map-table-desc" className="sr-only">
                This table contains the same data as the schematic tile map.
              </p>
              <table className="data-table" aria-describedby="map-table-desc">
                <caption className="sr-only">
                  Repeat intensity data by area (synthetic)
                </caption>
                <thead>
                  <tr>
                    <th scope="col" aria-sort={ariaSortFor('district')}>
                      <button
                        type="button"
                        className="sort-btn"
                        onClick={() => handleSort('district')}
                      >
                        District
                      </button>
                    </th>
                    <th scope="col" aria-sort={ariaSortFor('block')}>
                      <button
                        type="button"
                        className="sort-btn"
                        onClick={() => handleSort('block')}
                      >
                        Block
                      </button>
                    </th>
                    <th scope="col" aria-sort={ariaSortFor('ward')}>
                      <button
                        type="button"
                        className="sort-btn"
                        onClick={() => handleSort('ward')}
                      >
                        Ward
                      </button>
                    </th>
                    <th scope="col" className="num-col" aria-sort={ariaSortFor('complaint_count')}>
                      <button
                        type="button"
                        className="sort-btn"
                        onClick={() => handleSort('complaint_count')}
                      >
                        Complaints
                      </button>
                    </th>
                    <th scope="col" className="num-col" aria-sort={ariaSortFor('repeat_count')}>
                      <button
                        type="button"
                        className="sort-btn"
                        onClick={() => handleSort('repeat_count')}
                      >
                        Repeats
                      </button>
                    </th>
                    <th scope="col" className="num-col" aria-sort={ariaSortFor('repeat_rate')}>
                      <button
                        type="button"
                        className="sort-btn"
                        onClick={() => handleSort('repeat_rate')}
                      >
                        Repeat rate
                      </button>
                    </th>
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
                      <td className="num-col">{cell.complaint_count}</td>
                      <td className="num-col">{cell.repeat_count}</td>
                      <td className="num-col">{formatTableRate(cell.repeat_rate)}</td>
                      <td>
                        {intensityIcon(cell.repeat_rate)} {intensityLabel(cell.repeat_rate)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
