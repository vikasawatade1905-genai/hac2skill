import { CheckCircle2, Circle, Sparkles } from 'lucide-react';
import type { SimulationState } from '../types';

const PHASES = ['DETECT', 'COLLABORATE', 'DISPATCH', 'HAZARD', 'REPLAN', 'DELIVER'];

export function JudgeOverlay({ simulation }: { simulation: SimulationState }) {
  const activeIdx = PHASES.indexOf(simulation.current_phase);
  const completedAll = simulation.status === 'COMPLETED';

  return (
    <div className="border-b border-cyan-500/30 bg-gradient-to-r from-[#0b172a] via-[#0e1d36] to-[#0b172a] px-4 py-2.5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3 shrink-0">
      <div className="flex items-center gap-2.5 min-w-0">
        <span className="px-2 py-0.5 rounded bg-cyan-500/20 border border-cyan-400/40 text-cyan-300 text-[11px] font-mono flex items-center gap-1 shrink-0">
          <Sparkles className="w-3 h-3" />
          JUDGE MODE
        </span>
        <span className="text-xs text-slate-200 truncate">{simulation.caption}</span>
      </div>

      <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5 lg:pb-0">
        {PHASES.map((phase, idx) => {
          const isDone = completedAll || (activeIdx > idx && activeIdx !== -1);
          const isCurrent = !completedAll && activeIdx === idx;
          return (
            <div key={phase} className="flex items-center gap-1.5 shrink-0">
              <div
                className={`px-2 py-0.5 rounded text-[11px] font-mono flex items-center gap-1 border ${
                  isDone
                    ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
                    : isCurrent
                    ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/60'
                    : 'bg-slate-900 text-slate-500 border-slate-800'
                }`}
              >
                {isDone ? (
                  <CheckCircle2 className="w-3 h-3" />
                ) : (
                  <Circle className={`w-3 h-3 ${isCurrent ? 'fill-cyan-400 text-cyan-400' : ''}`} />
                )}
                {phase}
              </div>
              {idx < PHASES.length - 1 && <span className="text-slate-700 text-xs">→</span>}
            </div>
          );
        })}
      </div>
    </div>
  );
}
