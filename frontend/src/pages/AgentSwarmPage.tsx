import { useMemo, useState } from 'react';
import { ArrowRight, Bot, ChevronDown, ChevronRight, Cpu, HelpCircle } from 'lucide-react';
import type { DashboardState } from '../types';
import { formatTime, statusBadgeClass } from '../utils/format';

interface AgentSwarmPageProps {
  state: DashboardState;
  onInspectOperation: (opId: string) => void;
}

export function AgentSwarmPage({ state, onInspectOperation }: AgentSwarmPageProps) {
  const [selectedOp, setSelectedOp] = useState<string>('ALL');
  const [expandedExec, setExpandedExec] = useState<string | null>(null);

  const opIds = useMemo(
    () => Array.from(new Set(state.executions.map((e) => e.operation_id))),
    [state.executions]
  );

  const filteredExecs = useMemo(
    () => (selectedOp === 'ALL' ? state.executions : state.executions.filter((e) => e.operation_id === selectedOp)),
    [state.executions, selectedOp]
  );

  const activeAgents = useMemo(() => new Set(filteredExecs.map((e) => e.agent_name)), [filteredExecs]);

  const workflowStages = [
    ['Disaster Intake'],
    ['Orchestrator'],
    ['WeatherAgent', 'InventoryAgent'],
    ['RouteAgent', 'FleetAgent'],
    ['DispatchAgent'],
    ['MonitoringAgent'],
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-[#2B1D16]">Multi-Agent Swarm Architecture &amp; Live Flow</h2>
          <p className="text-xs text-[#5C473D]">
            DISASTER → ORCHESTRATOR → (WEATHER ‖ INVENTORY) → (ROUTE ‖ FLEET) → DISPATCH → MONITORING → REPLAN
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedOp}
            onChange={(e) => setSelectedOp(e.target.value)}
            aria-label="Select operation timeline"
            className="bg-white border border-[#E8C9B5] rounded-lg px-3 py-1.5 text-xs text-[#2B1D16]"
          >
            <option value="ALL">All Operations ({state.executions.length} executions)</option>
            {opIds.map((id) => (
              <option key={id} value={id}>
                Operation {id}
              </option>
            ))}
          </select>
          {selectedOp !== 'ALL' && (
            <button
              type="button"
              onClick={() => onInspectOperation(selectedOp)}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#FFE8D6] text-[#9A3412] border border-[#EAA582] hover:bg-[#FFD8BC] cursor-pointer flex items-center gap-1"
            >
              <HelpCircle className="w-3.5 h-3.5" aria-hidden="true" />
              Decision Trace
            </button>
          )}
        </div>
      </div>

      {/* Connected Swarm Flow Diagram */}
      <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 overflow-x-auto shadow-xs">
        <div className="flex items-center justify-between min-w-[780px] gap-2">
          {workflowStages.map((stage, idx) => (
            <div key={idx} className="flex items-center gap-2 flex-1">
              <div className="flex flex-col gap-2 w-full">
                {stage.map((node) => {
                  const hasRun = activeAgents.has(node) || (node === 'Disaster Intake' && state.requests.length > 0);
                  return (
                    <div
                      key={node}
                      className={`rounded-lg border px-3 py-2 text-center text-xs font-mono font-semibold transition ${
                        hasRun
                          ? 'bg-[#FFE3D0] border-[#D95D39] text-[#9A3412] shadow-xs'
                          : 'bg-[#FFF8F2] border-[#E8C9B5] text-[#5C473D]'
                      }`}
                    >
                      {node}
                    </div>
                  );
                })}
              </div>
              {idx < workflowStages.length - 1 && (
                <ArrowRight className="w-4 h-4 text-[#C2410C] shrink-0" aria-hidden="true" />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* 7 Agent Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5">
        {state.agents.map((ag) => (
          <div
            key={ag.name}
            className="rounded-xl border border-[#E8C9B5] bg-white p-4 flex flex-col justify-between space-y-3 shadow-xs"
          >
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-sm text-[#2B1D16] flex items-center gap-1.5">
                  <Cpu className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
                  {ag.name}
                </span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-semibold border ${statusBadgeClass(ag.status)}`}>
                  {ag.status}
                </span>
              </div>
              <p className="text-[11px] text-[#5C473D] leading-snug">{ag.responsibility}</p>
              <div className="rounded-lg bg-[#FFF8F2] border border-[#F0CFC0] p-2.5 text-xs text-[#2B1D16] leading-relaxed">
                {ag.last_reasoning}
              </div>
            </div>
            <div className="flex items-center justify-between text-[11px] font-mono text-[#5C473D] pt-1 border-t border-[#F5E4D8]">
              <span className="flex items-center gap-1">
                <Bot className="w-3 h-3 text-[#C2410C]" aria-hidden="true" />
                {ag.mode}
              </span>
              <span>Tasks: {ag.tasks_completed}</span>
              <span>Conf: {Math.round(ag.confidence * 100)}%</span>
            </div>
          </div>
        ))}
      </div>

      {/* Execution Timeline */}
      <div className="rounded-xl border border-[#E8C9B5] bg-white overflow-hidden shadow-xs">
        <div className="px-4 py-3 border-b border-[#F0CFC0] bg-[#FFF6EE] text-xs font-bold uppercase tracking-wider text-[#2B1D16]">
          Persisted Agent Execution Timeline ({filteredExecs.length})
        </div>
        <div className="divide-y divide-[#F5E4D8]">
          {filteredExecs.length === 0 ? (
            <div className="p-6 text-center text-xs text-[#5C473D]">No executions recorded yet.</div>
          ) : (
            filteredExecs.slice(0, 40).map((ex) => {
              const isOpen = expandedExec === ex.id;
              return (
                <div key={ex.id} className="p-3.5 text-xs">
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setExpandedExec(isOpen ? null : ex.id)}
                    className="w-full text-left flex items-center justify-between gap-2 cursor-pointer"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      {isOpen ? (
                        <ChevronDown className="w-4 h-4 text-[#5C473D] shrink-0" aria-hidden="true" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-[#5C473D] shrink-0" aria-hidden="true" />
                      )}
                      <span className="font-mono font-bold text-[#C2410C]">{ex.agent_name}</span>
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono border ${statusBadgeClass(ex.status)}`}>
                        {ex.status}
                      </span>
                      <span className="text-[#5C473D] truncate">{ex.reasoning}</span>
                    </div>
                    <span className="font-mono text-[#5C473D] shrink-0">
                      {ex.duration_ms}ms · {formatTime(ex.completed_at)}
                    </span>
                  </button>
                  {isOpen && (
                    <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3 pl-6">
                      <div>
                        <div className="text-[10px] font-mono font-semibold text-[#5C473D] mb-1">INPUT PAYLOAD</div>
                        <pre className="rounded bg-[#FFF8F2] border border-[#E8C9B5] p-2.5 text-[11px] text-[#2B1D16] overflow-auto max-h-48">
                          {JSON.stringify(ex.input, null, 2)}
                        </pre>
                      </div>
                      <div>
                        <div className="text-[10px] font-mono font-semibold text-[#5C473D] mb-1">OUTPUT PAYLOAD</div>
                        <pre className="rounded bg-[#FFF8F2] border border-[#E8C9B5] p-2.5 text-[11px] text-[#2B1D16] overflow-auto max-h-48">
                          {JSON.stringify(ex.output, null, 2)}
                        </pre>
                      </div>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
