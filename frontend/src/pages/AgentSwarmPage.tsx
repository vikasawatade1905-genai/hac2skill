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
          <h2 className="text-base font-semibold text-slate-100">Multi-Agent Swarm Architecture &amp; Live Flow</h2>
          <p className="text-xs text-slate-400">
            DISASTER → ORCHESTRATOR → (WEATHER ‖ INVENTORY) → (ROUTE ‖ FLEET) → DISPATCH → MONITORING → REPLAN
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedOp}
            onChange={(e) => setSelectedOp(e.target.value)}
            aria-label="Select operation timeline"
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200"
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
              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-cyan-500/15 text-cyan-200 border border-cyan-500/40 hover:bg-cyan-500/25 cursor-pointer flex items-center gap-1"
            >
              <HelpCircle className="w-3.5 h-3.5" aria-hidden="true" />
              Decision Trace
            </button>
          )}
        </div>
      </div>

      {/* Connected Swarm Flow Diagram */}
      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-4 overflow-x-auto">
        <div className="flex items-center justify-between min-w-[780px] gap-2">
          {workflowStages.map((stage, idx) => (
            <div key={idx} className="flex items-center gap-2 flex-1">
              <div className="flex flex-col gap-2 w-full">
                {stage.map((node) => {
                  const hasRun = activeAgents.has(node) || (node === 'Disaster Intake' && state.requests.length > 0);
                  return (
                    <div
                      key={node}
                      className={`rounded-lg border px-3 py-2 text-center text-xs font-mono transition ${
                        hasRun
                          ? 'bg-cyan-500/15 border-cyan-400/50 text-cyan-200 shadow-lg shadow-cyan-500/10'
                          : 'bg-slate-900/70 border-slate-800 text-slate-400'
                      }`}
                    >
                      {node}
                    </div>
                  );
                })}
              </div>
              {idx < workflowStages.length - 1 && <ArrowRight className="w-4 h-4 text-cyan-500/60 shrink-0" />}
            </div>
          ))}
        </div>
      </div>

      {/* 7 Agent Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5">
        {state.agents.map((ag) => (
          <div key={ag.name} className="rounded-xl border border-slate-800 bg-[#0d1424] p-4 flex flex-col justify-between space-y-3">
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-slate-100 flex items-center gap-1.5">
                  <Cpu className="w-4 h-4 text-cyan-400" />
                  {ag.name}
                </span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${statusBadgeClass(ag.status)}`}>
                  {ag.status}
                </span>
              </div>
              <p className="text-[11px] text-slate-400 leading-snug">{ag.responsibility}</p>
              <div className="rounded-lg bg-slate-950/70 border border-slate-800/80 p-2.5 text-xs text-slate-300 leading-relaxed">
                {ag.last_reasoning}
              </div>
            </div>
            <div className="flex items-center justify-between text-[11px] font-mono text-slate-400 pt-1 border-t border-slate-800/80">
              <span className="flex items-center gap-1">
                <Bot className="w-3 h-3 text-cyan-400" />
                {ag.mode}
              </span>
              <span>Tasks: {ag.tasks_completed}</span>
              <span>Conf: {Math.round(ag.confidence * 100)}%</span>
            </div>
          </div>
        ))}
      </div>

      {/* Execution Timeline */}
      <div className="rounded-xl border border-slate-800 bg-[#0d1424] overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-800 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Persisted Agent Execution Timeline ({filteredExecs.length})
        </div>
        <div className="divide-y divide-slate-800/70">
          {filteredExecs.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-500">No executions recorded yet.</div>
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
                        <ChevronDown className="w-4 h-4 text-slate-300 shrink-0" aria-hidden="true" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-slate-300 shrink-0" aria-hidden="true" />
                      )}
                      <span className="font-mono font-semibold text-cyan-300">{ex.agent_name}</span>
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono border ${statusBadgeClass(ex.status)}`}>
                        {ex.status}
                      </span>
                      <span className="text-slate-300 truncate">{ex.reasoning}</span>
                    </div>
                    <span className="font-mono text-slate-300 shrink-0">
                      {ex.duration_ms}ms · {formatTime(ex.completed_at)}
                    </span>
                  </button>
                  {isOpen && (
                    <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3 pl-6">
                      <div>
                        <div className="text-[10px] font-mono text-slate-400 mb-1">INPUT PAYLOAD</div>
                        <pre className="rounded bg-slate-950 border border-slate-800 p-2.5 text-[11px] text-slate-300 overflow-auto max-h-48">
                          {JSON.stringify(ex.input, null, 2)}
                        </pre>
                      </div>
                      <div>
                        <div className="text-[10px] font-mono text-slate-400 mb-1">OUTPUT PAYLOAD</div>
                        <pre className="rounded bg-slate-950 border border-slate-800 p-2.5 text-[11px] text-slate-300 overflow-auto max-h-48">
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
