import React, { useEffect, useRef, useState } from 'react';
import { SimulationController, SimulationSnapshot } from './engine/simulation';
import {
  Coord,
  PATHFINDING_ALGORITHMS,
  PRODUCT_SHELVES,
  PathfindingAlgorithm,
} from './engine/warehouse';
import { WarehouseGrid } from './components/WarehouseGrid';
import { AOStarModal, ComparisonModal, PythonGuideModal } from './components/Modals';

export default function App() {
  const controllerRef = useRef<SimulationController | null>(null);
  if (!controllerRef.current) {
    controllerRef.current = new SimulationController();
  }
  const controller = controllerRef.current;

  const [snapshot, setSnapshot] = useState<SimulationSnapshot>(() => controller.getSnapshot());
  const [showComparison, setShowComparison] = useState(false);
  const [showAOStar, setShowAOStar] = useState(false);
  const [showPythonGuide, setShowPythonGuide] = useState(false);

  const sync = () => setSnapshot(controller.getSnapshot());

  useEffect(() => {
    let rafId = 0;
    let lastTime = performance.now();

    const tick = (now: number) => {
      const dt = Math.min(0.1, (now - lastTime) / 1000);
      lastTime = now;

      const prevState = controller.robotState;
      const shouldUpdate =
        !controller.paused &&
        (prevState === 'MOVING' || prevState === 'LOCATING' || prevState === 'CHARGING');

      if (shouldUpdate) {
        controller.update(dt);
        setSnapshot(controller.getSnapshot());
      }
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [controller]);

  const handleCellClick = (pos: Coord) => {
    controller.handleGridClick(pos, false);
    sync();
  };

  const handleCellRightClick = (pos: Coord) => {
    controller.handleGridClick(pos, true);
    sync();
  };

  const openComparison = () => {
    controller.runComparison();
    sync();
    setShowAOStar(false);
    setShowPythonGuide(false);
    setShowComparison(true);
  };

  const openAOStar = () => {
    controller.refreshAOStarPreview();
    sync();
    setShowComparison(false);
    setShowPythonGuide(false);
    setShowAOStar(true);
  };

  const stateLabel = snapshot.paused ? 'PAUSED' : snapshot.robotState;
  const stateTextColor =
    stateLabel === 'ERROR'
      ? 'text-red-400'
      : stateLabel === 'PAUSED' || stateLabel === 'CHARGING'
        ? 'text-amber-400'
        : stateLabel === 'COMPLETED' || stateLabel === 'MOVING'
          ? 'text-emerald-400'
          : 'text-slate-300';

  const batteryBarColor =
    snapshot.batteryLevel > 50
      ? 'bg-emerald-500'
      : snapshot.batteryLevel > 20
        ? 'bg-amber-500'
        : 'bg-red-500';

  const products = Object.keys(PRODUCT_SHELVES);

  return (
    <div className="min-h-screen bg-[#0F172A] text-slate-100">
      {/* Three-Zone Top Bar */}
      <header className="border-b border-slate-800 bg-slate-900/90 px-6 py-3.5">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-8">
          <a
            href="#simulation"
            className="whitespace-nowrap shrink-0 text-base font-bold tracking-tight text-slate-100"
          >
            AI Warehouse Robot
          </a>

          <nav className="hidden items-center gap-6 text-sm font-medium text-slate-300 md:flex">
            <a
              href="#simulation"
              className="whitespace-nowrap shrink-0 transition-colors hover:text-white"
            >
              Simulation
            </a>
            <button
              type="button"
              onClick={openComparison}
              className="whitespace-nowrap shrink-0 transition-colors hover:text-white"
            >
              Compare Algorithms
            </button>
            <button
              type="button"
              onClick={openAOStar}
              className="whitespace-nowrap shrink-0 transition-colors hover:text-white"
            >
              AO* Task Plan
            </button>
            <button
              type="button"
              onClick={() => setShowPythonGuide(true)}
              className="whitespace-nowrap shrink-0 transition-colors hover:text-white"
            >
              Python Source
            </button>
          </nav>

          <div className="shrink-0">
            <button
              type="button"
              onClick={() => {
                controller.startOrder();
                sync();
              }}
              className="whitespace-nowrap shrink-0 rounded-md bg-emerald-600 px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-emerald-500"
            >
              Start Order
            </button>
          </div>
        </div>
      </header>

      {/* Main Two-Zone Workspace */}
      <main
        id="simulation"
        className="mx-auto grid max-w-[1440px] grid-cols-1 gap-6 p-6 xl:grid-cols-[auto_minmax(380px,1fr)]"
      >
        {/* Left Zone: Interactive Warehouse Stage + AO* Log */}
        <section className="flex flex-col gap-4">
          <WarehouseGrid
            warehouse={controller.warehouse}
            snapshot={snapshot}
            onCellClick={handleCellClick}
            onCellRightClick={handleCellRightClick}
          />

          <div className="rounded-lg border border-slate-800 bg-slate-900/90 p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">
                AO* Task Plan &amp; Event Log
              </h2>
              {snapshot.aoStarSummary?.found && (
                <span className="font-mono text-xs text-sky-400 tabular-nums">
                  Est. Cost {snapshot.aoStarSummary.totalEstimatedCost.toFixed(1)} ·{' '}
                  {snapshot.aoStarSummary.steps.length} subtasks
                </span>
              )}
            </div>
            {snapshot.aoStarSummary?.found && (
              <p className="mt-1.5 text-xs text-sky-300">
                {snapshot.aoStarSummary.selectedPlanLabel}
              </p>
            )}
            <div className="mt-2.5 space-y-1 border-t border-slate-800 pt-2.5 font-mono text-xs text-slate-300">
              {snapshot.eventLog.slice(-3).map((entry, idx) => (
                <div key={idx} className="truncate">
                  &gt; {entry}
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Right Zone: Control & Performance Deck */}
        <aside className="flex flex-col gap-4">
          {/* Robot Status & Battery */}
          <section className="rounded-lg border border-slate-800 bg-slate-900/90 p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">
                Robot Status &amp; Battery
              </h2>
              <span className={`font-mono text-xs font-semibold ${stateTextColor}`}>
                {stateLabel}
              </span>
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-xs text-slate-300 tabular-nums">
              <span>
                Pos ({snapshot.robotGridPos[0]}, {snapshot.robotGridPos[1]})
              </span>
              <span aria-hidden="true">·</span>
              <span>
                Next{' '}
                {snapshot.destination
                  ? `(${snapshot.destination[0]}, ${snapshot.destination[1]})`
                  : '-'}
              </span>
              <span aria-hidden="true">·</span>
              <span>
                Final ({snapshot.endPoint[0]}, {snapshot.endPoint[1]})
              </span>
            </div>

            <p className="mt-1.5 truncate text-xs text-sky-300">{snapshot.currentTask}</p>

            <div className="mt-3 flex items-center gap-3">
              <div className="relative h-4 flex-1 overflow-hidden rounded bg-slate-950 ring-1 ring-slate-700">
                <div
                  className={`h-full transition-all duration-150 ${batteryBarColor}`}
                  style={{ width: `${Math.max(0, Math.min(100, snapshot.batteryLevel))}%` }}
                />
                <span
                  className="absolute bottom-0 top-0 w-0.5 bg-white/80"
                  style={{ left: '20%' }}
                  title="20% Low-Battery Threshold"
                />
              </div>
              <span className="w-14 text-right font-mono text-xs font-semibold text-slate-100 tabular-nums">
                {snapshot.batteryLevel.toFixed(1)}%
              </span>
            </div>
          </section>

          {/* Order Management */}
          <section className="rounded-lg border border-slate-800 bg-slate-900/90 p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-100">
                Order Management
              </h2>
              <button
                type="button"
                onClick={() => {
                  controller.clearOrder();
                  sync();
                }}
                className="text-xs font-medium text-red-400 hover:text-red-300"
              >
                Clear Order
              </button>
            </div>

            <div className="mt-3 grid grid-cols-3 gap-2">
              {products.map((prod) => {
                const active = snapshot.selectedOrder.includes(prod);
                return (
                  <button
                    key={prod}
                    type="button"
                    onClick={() => {
                      controller.toggleProduct(prod);
                      sync();
                    }}
                    className={`whitespace-nowrap rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                      active
                        ? 'border-sky-400 bg-blue-600 text-white'
                        : 'border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700'
                    }`}
                  >
                    {prod}
                  </button>
                );
              })}
            </div>

            <div className="mt-3 space-y-1 text-xs text-slate-300">
              <div>
                <span className="text-slate-400">Order:</span>{' '}
                {snapshot.selectedOrder.length > 0 ? snapshot.selectedOrder.join(', ') : 'None'}
              </div>
              <div>
                <span className="text-slate-400">Pending:</span>{' '}
                <span className="text-amber-300">
                  {snapshot.pendingProducts.length > 0
                    ? snapshot.pendingProducts.join(', ')
                    : 'None'}
                </span>
                <span className="mx-1.5 text-slate-600">·</span>
                <span className="text-slate-400">Collected:</span>{' '}
                <span className="text-emerald-400">
                  {snapshot.collectedProducts.length > 0
                    ? snapshot.collectedProducts.join(', ')
                    : 'None'}
                </span>
              </div>
            </div>
          </section>

          {/* AI Algorithm Selection */}
          <section className="rounded-lg border border-slate-800 bg-slate-900/90 p-4">
            <h2 className="text-sm font-semibold text-slate-100">AI Algorithm Selection</h2>
            <div className="mt-2.5 grid grid-cols-4 gap-2">
              {PATHFINDING_ALGORITHMS.map((algo: PathfindingAlgorithm) => {
                const active = snapshot.selectedAlgorithm === algo;
                return (
                  <button
                    key={algo}
                    type="button"
                    onClick={() => {
                      controller.setAlgorithm(algo);
                      sync();
                    }}
                    className={`whitespace-nowrap rounded-md border px-2 py-1.5 text-xs font-semibold transition-colors ${
                      active
                        ? 'border-sky-400 bg-blue-600 text-white'
                        : 'border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700'
                    }`}
                  >
                    {algo}
                  </button>
                );
              })}
            </div>
            <div className="mt-2.5 grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={openAOStar}
                className="whitespace-nowrap rounded-md border border-violet-600/60 bg-violet-700/70 px-3 py-1.5 text-xs font-medium text-white hover:bg-violet-600"
              >
                AO* Task Plan Inspector
              </button>
              <button
                type="button"
                onClick={openComparison}
                className="whitespace-nowrap rounded-md border border-cyan-600/60 bg-cyan-700/70 px-3 py-1.5 text-xs font-medium text-white hover:bg-cyan-600"
              >
                Compare Algorithms
              </button>
            </div>
          </section>

          {/* Simulation Controls + Start/End Config */}
          <section className="rounded-lg border border-slate-800 bg-slate-900/90 p-4">
            <h2 className="text-sm font-semibold text-slate-100">Simulation Controls</h2>
            <div className="mt-2.5 grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => {
                  controller.startOrder();
                  sync();
                }}
                className="whitespace-nowrap rounded-md bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-600"
              >
                Start Order
              </button>
              <button
                type="button"
                onClick={() => {
                  controller.togglePause();
                  sync();
                }}
                className="whitespace-nowrap rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-100 hover:bg-slate-700"
              >
                {snapshot.paused ? 'Resume' : 'Pause'}
              </button>
              <button
                type="button"
                onClick={() => {
                  controller.reset();
                  sync();
                }}
                className="whitespace-nowrap rounded-md bg-red-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
              >
                Reset
              </button>
              <button
                type="button"
                onClick={() => {
                  controller.setGridClickMode('OBSTACLE');
                  sync();
                }}
                className={`whitespace-nowrap rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
                  snapshot.gridClickMode === 'OBSTACLE'
                    ? 'border-sky-400 bg-blue-600 text-white'
                    : 'border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700'
                }`}
              >
                Place Obstacle
              </button>
              <button
                type="button"
                onClick={() => {
                  controller.dropObstacleAhead();
                  sync();
                }}
                className="whitespace-nowrap rounded-md bg-amber-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-amber-600"
              >
                Drop Ahead
              </button>
              <button
                type="button"
                onClick={() => {
                  controller.triggerManualRecharge();
                  sync();
                }}
                className="whitespace-nowrap rounded-md bg-emerald-800 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
              >
                Recharge
              </button>
            </div>

            <div className="mt-2 grid grid-cols-3 gap-2 border-t border-slate-800 pt-2">
              <button
                type="button"
                onClick={() => {
                  controller.setGridClickMode('SET_START');
                  sync();
                }}
                className={`whitespace-nowrap rounded-md border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                  snapshot.gridClickMode === 'SET_START'
                    ? 'border-emerald-300 bg-emerald-600 text-white ring-2 ring-emerald-400/50'
                    : 'border-emerald-700 bg-emerald-800/80 text-emerald-100 hover:bg-emerald-700'
                }`}
              >
                Set Starting Point
              </button>
              <button
                type="button"
                onClick={() => {
                  controller.setGridClickMode('SET_END');
                  sync();
                }}
                className={`whitespace-nowrap rounded-md border px-2.5 py-1.5 text-xs font-semibold transition-colors ${
                  snapshot.gridClickMode === 'SET_END'
                    ? 'border-red-300 bg-red-600 text-white ring-2 ring-red-400/50'
                    : 'border-red-700 bg-red-800/80 text-red-100 hover:bg-red-700'
                }`}
              >
                Set Ending Point
              </button>
              <button
                type="button"
                onClick={() => {
                  controller.runDirectRoute();
                  sync();
                }}
                className="whitespace-nowrap rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs font-medium text-slate-100 hover:bg-slate-700"
              >
                Move S → E
              </button>
            </div>
          </section>

          {/* Performance Analysis */}
          <section className="rounded-lg border border-slate-800 bg-slate-900/90 p-4">
            <h2 className="text-sm font-semibold text-slate-100">Performance Analysis</h2>
            <div className="mt-2.5 grid grid-cols-2 gap-2 text-xs">
              {[
                ['Active Algorithm', snapshot.selectedAlgorithm],
                ['Final Destination', `(${snapshot.endPoint[0]}, ${snapshot.endPoint[1]})`],
                ['Last Search Time', `${snapshot.lastSearchTimeMs.toFixed(3)} ms`],
                [
                  'Nodes Explored',
                  `${snapshot.lastNodesExplored} last / ${snapshot.totalNodesExplored} total`,
                ],
                ['Planned Path Length', `${snapshot.plannedPathLength} steps`],
                ['Steps Executed', `${snapshot.stepsTaken} steps`],
                ['Total Movement Cost', `${snapshot.totalMovementCost}`],
                [
                  'Dynamic Obstacles',
                  `${snapshot.activeObstaclesCount} active (${snapshot.totalObstaclesAdded} added)`,
                ],
                ['Battery Consumed', `${snapshot.batteryConsumed.toFixed(1)}%`],
                ['Route Recalculations', `${snapshot.recalculations}`],
              ].map(([label, value]) => (
                <div
                  key={label}
                  className="rounded border border-slate-800 bg-slate-950/60 px-2.5 py-1.5"
                >
                  <div className="text-[11px] text-slate-400">{label}</div>
                  <div className="mt-0.5 font-mono font-semibold text-slate-100 tabular-nums">
                    {value}
                  </div>
                </div>
              ))}
            </div>
          </section>
        </aside>
      </main>

      <ComparisonModal
        open={showComparison}
        onClose={() => setShowComparison(false)}
        results={snapshot.comparisonResults}
        pair={snapshot.comparisonPair}
      />
      <AOStarModal
        open={showAOStar}
        onClose={() => setShowAOStar(false)}
        summary={snapshot.aoStarSummary}
      />
      <PythonGuideModal
        open={showPythonGuide}
        onClose={() => setShowPythonGuide(false)}
      />
    </div>
  );
}
