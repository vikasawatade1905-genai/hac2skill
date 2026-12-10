import { useMemo, useState } from 'react';
import { HelpCircle, Terminal } from 'lucide-react';
import type { EventLog } from '../types';
import { formatTime } from '../utils/format';

interface ActivityFeedProps {
  events: EventLog[];
  onInspectOperation: (operationId: string) => void;
  compact?: boolean;
}

export function ActivityFeed({ events, onInspectOperation, compact = false }: ActivityFeedProps) {
  const [opFilter, setOpFilter] = useState<string>('ALL');

  const opIds = useMemo(() => {
    const ids = Array.from(new Set(events.map((e) => e.operation_id).filter(Boolean)));
    return ids.slice(0, 12);
  }, [events]);

  const filtered = useMemo(() => {
    const list = opFilter === 'ALL' ? events : events.filter((e) => e.operation_id === opFilter);
    return compact ? list.slice(0, 30) : list;
  }, [events, opFilter, compact]);

  return (
    <section
      aria-label="Live Agent Activity Feed"
      className="rounded-xl border border-slate-800 bg-[#0d1424] flex flex-col h-full overflow-hidden"
    >
      <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-cyan-400" aria-hidden="true" />
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Live Agent Activity Feed
          </h2>
        </div>
        <select
          value={opFilter}
          onChange={(e) => setOpFilter(e.target.value)}
          aria-label="Filter activity by operation"
          className="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-[11px] text-slate-200"
        >
          <option value="ALL">All Operations</option>
          {opIds.map((id) => (
            <option key={id} value={id}>
              {id}
            </option>
          ))}
        </select>
      </div>

      <div role="log" aria-live="polite" className="flex-1 overflow-y-auto divide-y divide-slate-800/70">
        {filtered.length === 0 ? (
          <div className="p-6 text-center text-xs text-slate-300">
            No agent activity yet. Click <strong>RUN DISASTER SIMULATION</strong> or submit an Emergency Request.
          </div>
        ) : (
          filtered.map((ev) => (
            <div key={ev.event_id} className="p-3 hover:bg-slate-900/50 transition space-y-1">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-cyan-500/15 text-cyan-200 border border-cyan-500/30 shrink-0">
                    {ev.source_agent}
                  </span>
                  <span className="text-[11px] font-mono text-slate-200 truncate">{ev.event_type}</span>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {ev.operation_id && ev.operation_id !== 'HAZARD' && (
                    <button
                      type="button"
                      onClick={() => onInspectOperation(ev.operation_id)}
                      className="text-[10px] font-mono text-cyan-300 hover:text-cyan-200 flex items-center gap-0.5 cursor-pointer"
                      aria-label={`Open Decision Trace for operation ${ev.operation_id}`}
                    >
                      <HelpCircle className="w-3 h-3" aria-hidden="true" />
                      Why?
                    </button>
                  )}
                  <span className="text-[10px] font-mono text-slate-300">{formatTime(ev.timestamp)}</span>
                </div>
              </div>
              {ev.reasoning && <p className="text-xs text-slate-300 leading-snug">{ev.reasoning}</p>}
            </div>
          ))
        )}
      </div>
    </section>
  );
}
