import { CheckCircle2, Circle, Sparkles } from 'lucide-react';
import type { SimulationState } from '../types';

const PHASES = ['DETECT', 'COLLABORATE', 'DISPATCH', 'HAZARD', 'REPLAN', 'DELIVER'];

export function JudgeOverlay({ simulation }: { simulation: SimulationState }) {
  const activeIdx = PHASES.indexOf(simulation.current_phase);
  const completedAll = simulation.status === 'COMPLETED';

  return (
    <section
      aria-label="Judge Mode Simulation Progress"
      className="border-b border-[#F0CFC0] bg-gradient-to-r from-[#FFF0E5] via-[#FFE8D6] to-[#FFF0E5] px-4 py-2.5 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3 shrink-0"
    >
      <div className="flex items-center gap-2.5 min-w-0">
        <span className="px-2 py-0.5 rounded-md bg-white border border-[#EAA582] text-[#9A3412] text-[11px] font-mono font-semibold flex items-center gap-1 shrink-0">
          <Sparkles className="w-3 h-3" aria-hidden="true" />
          JUDGE MODE
        </span>
        <span role="status" aria-live="polite" className="text-xs font-medium text-[#2B1D16] truncate">
          {simulation.caption}
        </span>
      </div>

      <ol className="flex items-center gap-1.5 overflow-x-auto pb-0.5 lg:pb-0" aria-label="Simulation phases">
        {PHASES.map((phase, idx) => {
          const isDone = completedAll || (activeIdx > idx && activeIdx !== -1);
          const isCurrent = !completedAll && activeIdx === idx;
          return (
            <li key={phase} className="flex items-center gap-1.5 shrink-0">
              <div
                aria-current={isCurrent ? 'step' : undefined}
                className={`px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold flex items-center gap-1 border ${
                  isDone
                    ? 'bg-emerald-100 text-emerald-900 border-emerald-300'
                    : isCurrent
                    ? 'bg-[#C2410C] text-white border-[#9A3412]'
                    : 'bg-white text-[#5C473D] border-[#E8C9B5]'
                }`}
              >
                {isDone ? (
                  <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                ) : (
                  <Circle className={`w-3 h-3 ${isCurrent ? 'fill-white text-white' : ''}`} aria-hidden="true" />
                )}
                {phase}
              </div>
              {idx < PHASES.length - 1 && (
                <span className="text-[#8C6A5B] text-xs" aria-hidden="true">
                  →
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
