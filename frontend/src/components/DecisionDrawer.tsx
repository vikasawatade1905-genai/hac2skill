import { useEffect, useState } from 'react';
import { Bot, CheckCircle2, ShieldCheck, X, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { OperationTrace } from '../types';
import { formatTime, statusBadgeClass } from '../utils/format';

interface DecisionDrawerProps {
  operationId: string | null;
  onClose: () => void;
}

export function DecisionDrawer({ operationId, onClose }: DecisionDrawerProps) {
  const [trace, setTrace] = useState<OperationTrace | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (!operationId) return;
    setLoading(true);
    setErr(null);
    api
      .getOperationTrace(operationId)
      .then(setTrace)
      .catch((e: Error) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [operationId]);

  if (!operationId) return null;

  return (
    <div className="fixed inset-0 z-[1200] bg-black/60 backdrop-blur-xs flex justify-end">
      <div className="w-full max-w-2xl bg-[#0b1120] border-l border-slate-800 h-full flex flex-col shadow-2xl">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
          <div>
            <div className="text-xs font-mono text-cyan-400">EXPLAINABILITY &amp; DECISION TRACE</div>
            <h2 className="text-base font-semibold text-slate-100">Operation {operationId}</h2>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
            aria-label="Close drawer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loading && <div className="text-sm text-slate-400">Loading operation trace...</div>}
          {err && <div className="text-sm text-red-400">{err}</div>}

          {trace && (
            <>
              {trace.request && (
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-slate-100">{trace.request.title}</span>
                    <span className={`px-2 py-0.5 rounded text-[11px] font-mono border ${statusBadgeClass(trace.request.status)}`}>
                      {trace.request.status}
                    </span>
                  </div>
                  <div className="text-xs text-slate-400 flex flex-wrap gap-3">
                    <span>Zone {trace.request.zone_code}</span>
                    <span>Priority Score: {trace.request.priority_score}</span>
                    <span>Mode: {trace.request.mode}</span>
                  </div>
                </div>
              )}

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5 flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-cyan-400" />
                  Why? Ordered Decision Steps
                </h3>
                <div className="space-y-3">
                  {(trace.request?.decision_trace || []).map((step, idx) => (
                    <div key={idx} className="rounded-lg border border-slate-800 bg-slate-900/50 p-3.5 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-cyan-300">{step.step}</span>
                        <div className="flex items-center gap-1.5">
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-800 text-slate-300 border border-slate-700 flex items-center gap-1">
                            <Bot className="w-2.5 h-2.5" />
                            {step.mode}
                          </span>
                          <span className="text-[11px] font-mono text-slate-400">
                            conf {Math.round(step.confidence * 100)}%
                          </span>
                        </div>
                      </div>
                      <div className="text-xs font-medium text-slate-100">{step.decision}</div>
                      <p className="text-xs text-slate-400 leading-relaxed">{step.reasoning}</p>

                      {step.rejected_routes && step.rejected_routes.length > 0 && (
                        <div className="pt-2 border-t border-slate-800/80 space-y-1">
                          <div className="text-[11px] font-mono text-amber-300">Rejected / Alternative Routes Considered:</div>
                          {step.rejected_routes.map((r, rIdx) => (
                            <div key={rIdx} className="text-[11px] text-slate-400 flex items-start gap-1.5">
                              <XCircle className="w-3.5 h-3.5 text-red-400 shrink-0 mt-0.5" />
                              <span>
                                <strong className="text-slate-300">{r.name}</strong> ({r.level} {r.score}/100): {r.reason}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
                  Persisted Agent Executions ({trace.executions.length})
                </h3>
                <div className="space-y-2">
                  {trace.executions.map((ex) => (
                    <div key={ex.id} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-mono font-semibold text-slate-200 flex items-center gap-1.5">
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                          {ex.agent_name}
                        </span>
                        <span className="text-slate-500 font-mono">
                          {ex.duration_ms} ms · {formatTime(ex.completed_at)}
                        </span>
                      </div>
                      <p className="text-slate-400">{ex.reasoning}</p>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
