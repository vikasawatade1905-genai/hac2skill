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
      className="rounded-xl border border-[#E8C9B5] bg-white flex flex-col h-full overflow-hidden shadow-xs"
    >
      <div className="px-4 py-3 border-b border-[#F0CFC0] bg-[#FFF6EE] flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-[#2B1D16]">
            Live Agent Activity Feed
          </h2>
        </div>
        <select
          value={opFilter}
          onChange={(e) => setOpFilter(e.target.value)}
          aria-label="Filter activity by operation"
          className="bg-white border border-[#E8C9B5] rounded px-2 py-1 text-[11px] text-[#2B1D16]"
        >
          <option value="ALL">All Operations</option>
          {opIds.map((id) => (
            <option key={id} value={id}>
              {id}
            </option>
          ))}
        </select>
      </div>

      <div role="log" aria-live="polite" className="flex-1 overflow-y-auto divide-y divide-[#F5E4D8]">
        {filtered.length === 0 ? (
          <div className="p-6 text-center text-xs text-[#5C473D]">
            No agent activity yet. Click <strong>RUN DISASTER SIMULATION</strong> or submit an Emergency Request.
          </div>
        ) : (
          filtered.map((ev) => (
            <div key={ev.event_id} className="p-3 hover:bg-[#FFF9F4] transition space-y-1">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 min-w-0">
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold bg-[#FFE8D6] text-[#9A3412] border border-[#F4B896] shrink-0">
                    {ev.source_agent}
                  </span>
                  <span className="text-[11px] font-mono font-medium text-[#2B1D16] truncate">{ev.event_type}</span>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {ev.operation_id && ev.operation_id !== 'HAZARD' && (
                    <button
                      type="button"
                      onClick={() => onInspectOperation(ev.operation_id)}
                      className="text-[10px] font-mono font-semibold text-[#C2410C] hover:text-[#9A3412] flex items-center gap-0.5 cursor-pointer"
                      aria-label={`Open Decision Trace for operation ${ev.operation_id}`}
                    >
                      <HelpCircle className="w-3 h-3" aria-hidden="true" />
                      Why?
                    </button>
                  )}
                  <span className="text-[10px] font-mono text-[#5C473D]">{formatTime(ev.timestamp)}</span>
                </div>
              </div>
              {ev.reasoning && <p className="text-xs text-[#5C473D] leading-snug">{ev.reasoning}</p>}
            </div>
          ))
        )}
      </div>
    </section>
  );
}
