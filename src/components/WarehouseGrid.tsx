import React from 'react';
import {
  Coord,
  PRODUCT_SHORT_CODES,
  Warehouse,
  coordKey,
  sameCoord,
} from '../engine/warehouse';
import { GridClickMode, SimulationSnapshot } from '../engine/simulation';

interface WarehouseGridProps {
  warehouse: Warehouse;
  snapshot: SimulationSnapshot;
  onCellClick: (pos: Coord) => void;
  onCellRightClick: (pos: Coord) => void;
}

const CELL_SIZE = 48;

const LEGEND_ITEMS = [
  { label: 'Open (1)', color: 'bg-slate-200 border-slate-400' },
  { label: 'Wall', color: 'bg-slate-700 border-slate-600' },
  { label: 'Traffic (5)', color: 'bg-orange-300 border-orange-400' },
  { label: 'Start (S)', color: 'bg-emerald-500 border-emerald-400' },
  { label: 'End (E)', color: 'bg-red-500 border-red-400' },
  { label: 'Shelf', color: 'bg-violet-300 border-violet-400' },
  { label: 'Charger', color: 'bg-emerald-300 border-emerald-400' },
  { label: 'Packing', color: 'bg-yellow-300 border-yellow-400' },
  { label: 'Explored', color: 'bg-sky-400 border-sky-300' },
  { label: 'Path', color: 'bg-orange-500 border-orange-400' },
];

export const WarehouseGrid: React.FC<WarehouseGridProps> = ({
  warehouse,
  snapshot,
  onCellClick,
  onCellRightClick,
}) => {
  const exploredSet = new Set(snapshot.exploredCells.map(coordKey));

  const getModeHint = (mode: GridClickMode): string | null => {
    if (mode === 'SET_START') return 'Click any open cell to place Starting Point (S)';
    if (mode === 'SET_END') return 'Click any open cell to place Ending Point (E)';
    if (mode === 'OBSTACLE') return 'Click any open or traffic cell to toggle a dynamic obstacle';
    return null;
  };

  const modeHint = getModeHint(snapshot.gridClickMode);

  const batteryColor =
    snapshot.batteryLevel > 50
      ? '#22c55e'
      : snapshot.batteryLevel > 20
        ? '#f59e0b'
        : '#ef4444';

  const gridWidth = snapshot.cols * CELL_SIZE;
  const gridHeight = snapshot.rows * CELL_SIZE;

  const pathPoints = snapshot.currentPath
    .map(([r, c]) => `${c * CELL_SIZE + CELL_SIZE / 2},${r * CELL_SIZE + CELL_SIZE / 2}`)
    .join(' ');

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between text-xs text-slate-400">
        <div className="flex items-center gap-2">
          <span className="font-medium text-slate-200">Warehouse Floor (12 × 16)</span>
          <span aria-hidden="true">·</span>
          <span className="font-mono tabular-nums">
            Start ({snapshot.startPoint[0]}, {snapshot.startPoint[1]})
          </span>
          <span aria-hidden="true">·</span>
          <span className="font-mono tabular-nums">
            End ({snapshot.endPoint[0]}, {snapshot.endPoint[1]})
          </span>
        </div>
        {modeHint ? (
          <span className="font-medium text-sky-300">{modeHint}</span>
        ) : (
          <span>Right-click any floor cell to toggle an obstacle</span>
        )}
      </div>

      <div className="relative inline-block self-start rounded-lg border border-slate-700 bg-slate-900 p-2">
        <div
          className="relative select-none"
          style={{ width: gridWidth, height: gridHeight }}
        >
          {/* Grid Cells */}
          <div
            className="grid"
            style={{
              gridTemplateColumns: `repeat(${snapshot.cols}, ${CELL_SIZE}px)`,
              gridTemplateRows: `repeat(${snapshot.rows}, ${CELL_SIZE}px)`,
            }}
          >
            {Array.from({ length: snapshot.rows }).map((_, r) =>
              Array.from({ length: snapshot.cols }).map((__, c) => {
                const pos: Coord = [r, c];
                const ctype = warehouse.getCellType(pos);
                const isExplored =
                  exploredSet.has(coordKey(pos)) && ctype !== '1' && ctype !== 'D';
                const isStart = sameCoord(pos, snapshot.startPoint);
                const isEnd = sameCoord(pos, snapshot.endPoint);
                const isActiveDest = sameCoord(pos, snapshot.destination);

                let bgClass = 'bg-slate-200 text-slate-800';
                if (ctype === '1') bgClass = 'bg-slate-700 text-slate-400';
                else if (ctype === '5') bgClass = 'bg-orange-300 text-orange-950';
                else if (ctype === 'R') bgClass = 'bg-blue-200 text-slate-900';
                else if (ctype === 'S') bgClass = 'bg-violet-300 text-violet-950';
                else if (ctype === 'C') bgClass = 'bg-emerald-300 text-emerald-950';
                else if (ctype === 'P') bgClass = 'bg-yellow-300 text-amber-950';
                else if (ctype === 'D') bgClass = 'bg-red-600 text-white';

                const product = ctype === 'S' ? warehouse.getProductAt(pos) : undefined;
                const shortCode = product ? PRODUCT_SHORT_CODES[product] : 'SHF';

                const hoverRing =
                  snapshot.gridClickMode === 'SET_START'
                    ? 'hover:ring-2 hover:ring-inset hover:ring-emerald-500 cursor-crosshair'
                    : snapshot.gridClickMode === 'SET_END' || snapshot.gridClickMode === 'OBSTACLE'
                      ? 'hover:ring-2 hover:ring-inset hover:ring-red-500 cursor-crosshair'
                      : 'cursor-pointer';

                return (
                  <button
                    key={`${r}-${c}`}
                    type="button"
                    onClick={() => onCellClick(pos)}
                    onContextMenu={(e) => {
                      e.preventDefault();
                      onCellRightClick(pos);
                    }}
                    title={`Cell (${r}, ${c})`}
                    className={`relative flex items-center justify-center border border-slate-400/60 font-mono text-[11px] font-semibold transition-colors ${bgClass} ${hoverRing}`}
                  >
                    {isExplored && (
                      <span className="pointer-events-none absolute inset-0 bg-sky-400/45" />
                    )}

                    {/* Cell text */}
                    {ctype === 'R' && (
                      <span className="absolute left-1 top-0.5 text-[10px] font-bold">R</span>
                    )}
                    {ctype === '5' && (
                      <span className="absolute left-1 top-0.5 text-[10px] font-bold">5</span>
                    )}
                    {ctype === 'C' && <span className="relative z-10 text-[11px]">CHG</span>}
                    {ctype === 'P' && <span className="relative z-10 text-[11px]">PACK</span>}
                    {ctype === 'D' && <span className="relative z-10 text-[11px]">OBS</span>}
                    {ctype === 'S' && (
                      <div className="relative z-10 flex flex-col items-center leading-tight">
                        <span className="text-[9px] opacity-75">S</span>
                        <span className="text-[10px] font-bold">{shortCode}</span>
                      </div>
                    )}

                    {/* Starting Point Indicator: Green (S) */}
                    {isStart && (
                      <>
                        <span className="pointer-events-none absolute inset-0.5 rounded-sm border-2 border-emerald-500" />
                        <span className="pointer-events-none absolute right-0.5 top-0.5 z-20 flex h-3.5 w-4 items-center justify-center rounded-[2px] bg-emerald-500 text-[9px] font-bold text-slate-950">
                          S
                        </span>
                      </>
                    )}

                    {/* Ending Point Indicator: Red (E) */}
                    {isEnd && (
                      <>
                        <span className="pointer-events-none absolute inset-0.5 rounded-sm border-2 border-red-500" />
                        <span className="pointer-events-none absolute bottom-0.5 right-0.5 z-20 flex h-3.5 w-4 items-center justify-center rounded-[2px] bg-red-500 text-[9px] font-bold text-white">
                          E
                        </span>
                      </>
                    )}

                    {isActiveDest && !isEnd && (
                      <span className="pointer-events-none absolute inset-1 rounded-sm border-2 border-red-500" />
                    )}
                  </button>
                );
              })
            )}
          </div>

          {/* SVG Path & Animated Robot Layer */}
          <svg
            width={gridWidth}
            height={gridHeight}
            className="pointer-events-none absolute inset-0 z-10"
          >
            {snapshot.currentPath.length >= 2 && (
              <>
                <polyline
                  points={pathPoints}
                  fill="none"
                  stroke="#ea580c"
                  strokeWidth={4}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
                {snapshot.currentPath.slice(1).map(([r, c], idx) => (
                  <circle
                    key={idx}
                    cx={c * CELL_SIZE + CELL_SIZE / 2}
                    cy={r * CELL_SIZE + CELL_SIZE / 2}
                    r={4.5}
                    fill="#f97316"
                  />
                ))}
              </>
            )}

            {/* Animated Robot */}
            <g
              transform={`translate(${
                snapshot.robotPixelPos[1] * CELL_SIZE + CELL_SIZE / 2
              }, ${snapshot.robotPixelPos[0] * CELL_SIZE + CELL_SIZE / 2})`}
            >
              <circle r={16} fill="#60a5fa" />
              <circle r={12.5} fill="#1e40af" />
              <circle r={4.5} fill={batteryColor} />
            </g>
          </svg>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-lg border border-slate-800 bg-slate-900/80 px-3 py-2 text-xs text-slate-300">
        {LEGEND_ITEMS.map((item) => (
          <div key={item.label} className="flex items-center gap-1.5">
            <span className={`inline-block h-3 w-3 rounded-[3px] border ${item.color}`} />
            <span>{item.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
};
