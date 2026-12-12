import React from 'react';
import { X, Copy, Check } from 'lucide-react';
import { ALGORITHM_EXPLANATIONS, SearchResult } from '../engine/algorithms';
import { AOStarSummary } from '../engine/aostar';
import { Coord } from '../engine/warehouse';

interface ComparisonModalProps {
  open: boolean;
  onClose: () => void;
  results: SearchResult[];
  pair: [Coord, Coord];
}

export const ComparisonModal: React.FC<ComparisonModalProps> = ({
  open,
  onClose,
  results,
  pair,
}) => {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4">
      <div className="max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 p-6">
        <div className="flex items-center justify-between border-b border-slate-800 pb-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-100">
              Algorithm Comparison Module
            </h2>
            <p className="mt-1 font-mono text-xs text-sky-400 tabular-nums">
              Start ({pair[0][0]}, {pair[0][1]}) → Goal ({pair[1][0]}, {pair[1][1]})
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-slate-700 bg-slate-800 p-1.5 text-slate-300 hover:bg-slate-700 hover:text-white"
            aria-label="Close comparison modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 overflow-x-auto rounded-md border border-slate-800">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-800/80 text-xs font-semibold text-slate-300">
              <tr>
                <th className="px-4 py-2.5">Algorithm</th>
                <th className="px-4 py-2.5">Found</th>
                <th className="px-4 py-2.5">Path Length</th>
                <th className="px-4 py-2.5">Total Path Cost</th>
                <th className="px-4 py-2.5">Nodes Explored</th>
                <th className="px-4 py-2.5">Execution Time</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 font-mono text-xs tabular-nums">
              {results.map((res) => (
                <tr key={res.algorithm} className="hover:bg-slate-800/40">
                  <td className="px-4 py-2.5 font-sans font-semibold text-slate-100">
                    {res.algorithm}
                  </td>
                  <td className="px-4 py-2.5">
                    {res.found ? (
                      <span className="text-emerald-400">Yes</span>
                    ) : (
                      <span className="text-red-400">No</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-slate-200">
                    {res.found ? `${res.pathLength} steps` : '-'}
                  </td>
                  <td className="px-4 py-2.5 text-slate-200">
                    {res.found ? `${res.totalCost}` : '-'}
                  </td>
                  <td className="px-4 py-2.5 text-slate-200">{res.nodesExplored}</td>
                  <td className="px-4 py-2.5 text-slate-200">
                    {res.executionTimeMs.toFixed(3)} ms
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-6 space-y-3">
          <h3 className="text-sm font-semibold text-slate-200">
            Theoretical &amp; Empirical Differences
          </h3>
          <div className="grid gap-3 md:grid-cols-2">
            {ALGORITHM_EXPLANATIONS.map((item) => (
              <div
                key={item.title}
                className="rounded-md border border-slate-800 bg-slate-950/60 p-3.5"
              >
                <div className="text-xs font-semibold text-emerald-400">{item.title}</div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{item.body}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};

interface AOStarModalProps {
  open: boolean;
  onClose: () => void;
  summary: AOStarSummary | null;
}

export const AOStarModal: React.FC<AOStarModalProps> = ({ open, onClose, summary }) => {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4">
      <div className="max-h-[90vh] w-full max-w-5xl overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 p-6">
        <div className="flex items-center justify-between border-b border-slate-800 pb-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-100">
              AO* Task Planning — AND-OR Solution Graph
            </h2>
            {summary && summary.found && (
              <p className="mt-1 font-mono text-xs text-sky-400 tabular-nums">
                {summary.selectedPlanLabel} · Total Est. Cost: {summary.totalEstimatedCost.toFixed(1)} · Nodes Expanded: {summary.nodesExpanded}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-slate-700 bg-slate-800 p-1.5 text-slate-300 hover:bg-slate-700 hover:text-white"
            aria-label="Close AO* modal"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {!summary || !summary.found ? (
          <p className="mt-4 text-sm text-amber-400">
            No valid AO* plan available. Select reachable products in the Order Management panel.
          </p>
        ) : (
          <div className="mt-5 grid gap-5 lg:grid-cols-2">
            <div className="space-y-4">
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-amber-400">
                  Alternative Plans Evaluated
                </h3>
                <div className="mt-2 space-y-1.5 rounded-md border border-slate-800 bg-slate-950/60 p-3 font-mono text-xs">
                  {summary.alternativePlans.map((alt, idx) => (
                    <div
                      key={idx}
                      className={`flex items-center justify-between gap-2 ${
                        alt.isBest ? 'font-semibold text-emerald-400' : 'text-slate-300'
                      }`}
                    >
                      <span className="truncate">
                        {alt.isBest ? '[SELECTED] ' : ''}
                        {alt.label}
                      </span>
                      <span className="shrink-0 tabular-nums">cost={alt.cost.toFixed(1)}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-sky-400">
                  Linearized Subtask Execution Plan
                </h3>
                <ol className="mt-2 space-y-1.5 rounded-md border border-slate-800 bg-slate-950/60 p-3 font-mono text-xs text-slate-200">
                  {summary.steps.map((step, idx) => (
                    <li key={idx}>
                      {idx + 1}. [{step.action}] {step.description}
                    </li>
                  ))}
                </ol>
              </div>
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-violet-400">
                Selected AND-OR Solution Subgraph
              </h3>
              <pre className="mt-2 max-h-[420px] overflow-auto rounded-md border border-slate-800 bg-slate-950/80 p-3 font-mono text-[11px] leading-relaxed text-slate-200">
                {summary.solutionTreeLines.join('\n')}
              </pre>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

const PYTHON_PROJECT_FILES = [
  'AI_Warehouse_Robot/main.py',
  'AI_Warehouse_Robot/config.py',
  'AI_Warehouse_Robot/warehouse.py',
  'AI_Warehouse_Robot/robot.py',
  'AI_Warehouse_Robot/task_planner.py',
  'AI_Warehouse_Robot/algorithms/__init__.py',
  'AI_Warehouse_Robot/algorithms/bfs.py',
  'AI_Warehouse_Robot/algorithms/ucs.py',
  'AI_Warehouse_Robot/algorithms/astar.py',
  'AI_Warehouse_Robot/algorithms/greedy.py',
  'AI_Warehouse_Robot/algorithms/aostar.py',
  'AI_Warehouse_Robot/simulation.py',
  'AI_Warehouse_Robot/battery.py',
  'AI_Warehouse_Robot/obstacle_manager.py',
  'AI_Warehouse_Robot/performance.py',
  'AI_Warehouse_Robot/ui.py',
  'AI_Warehouse_Robot/tests/test_warehouse_ai.py',
  'AI_Warehouse_Robot/requirements.txt',
  'AI_Warehouse_Robot/README.md',
];

interface PythonGuideModalProps {
  open: boolean;
  onClose: () => void;
}

export const PythonGuideModal: React.FC<PythonGuideModalProps> = ({ open, onClose }) => {
  const [copied, setCopied] = React.useState(false);

  if (!open) return null;

  const runCmd = 'cd AI_Warehouse_Robot && pip install -r requirements.txt && python main.py';

  const handleCopy = () => {
    navigator.clipboard?.writeText(runCmd);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4">
      <div className="max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-lg border border-slate-700 bg-slate-900 p-6">
        <div className="flex items-center justify-between border-b border-slate-800 pb-4">
          <h2 className="text-lg font-semibold text-slate-100">
            Python &amp; Pygame Desktop Project Structure
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-slate-700 bg-slate-800 p-1.5 text-slate-300 hover:bg-slate-700 hover:text-white"
            aria-label="Close Python guide"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-4 text-sm text-slate-300">
          All Python/Pygame desktop files (including User-Configurable Starting Point &amp; Ending
          Point and all 14 passing unit tests) are saved in the workspace directory{' '}
          <code className="font-mono text-sky-400">AI_Warehouse_Robot/</code>.
        </p>

        <div className="mt-4 flex items-center justify-between rounded-md border border-slate-800 bg-slate-950 px-3 py-2 font-mono text-xs text-emerald-400">
          <span>{runCmd}</span>
          <button
            type="button"
            onClick={handleCopy}
            className="flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-slate-200 hover:bg-slate-700"
          >
            {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            <span>{copied ? 'Copied' : 'Copy'}</span>
          </button>
        </div>

        <div className="mt-4 grid gap-1.5 rounded-md border border-slate-800 bg-slate-950/60 p-4 font-mono text-xs text-slate-300 sm:grid-cols-2">
          {PYTHON_PROJECT_FILES.map((file) => (
            <div key={file} className="truncate">
              {file}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
