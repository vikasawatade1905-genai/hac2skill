import { useEffect, useRef, useState } from 'react';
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
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!operationId) return;
    closeBtnRef.current?.focus();
    setLoading(true);
    setErr(null);
    api
      .getOperationTrace(operationId)
      .then(setTrace)
      .catch((e: Error) => setErr(e.message))
      .finally(() => setLoading(false));
  }, [operationId]);

  useEffect(() => {
    if (!operationId) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [operationId, onClose]);

  if (!operationId) return null;

  return (
    <div
      className="fixed inset-0 z-[1200] bg-[#2B1D16]/40 backdrop-blur-xs flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="decision-drawer-title"
    >
      <div className="w-full max-w-2xl bg-[#FFFBF7] border-l border-[#E8C9B5] h-full flex flex-col shadow-2xl">
        <div className="px-5 py-4 border-b border-[#F0CFC0] bg-[#FFF4EB] flex items-center justify-between">
          <div>
            <div className="text-xs font-mono font-semibold text-[#C2410C]">EXPLAINABILITY &amp; DECISION TRACE</div>
            <h2 id="decision-drawer-title" className="text-base font-bold text-[#2B1D16]">
              Operation {operationId}
            </h2>
          </div>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg bg-white border border-[#E8C9B5] hover:bg-[#FFF0E5] text-[#4A352B] cursor-pointer"
            aria-label="Close Decision Trace drawer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loading && (
            <div role="status" className="text-sm text-[#5C473D]">
              Loading operation trace...
            </div>
          )}
          {err && (
            <div role="alert" className="text-sm text-rose-800">
              {err}
            </div>
          )}

          {trace && (
            <>
              {trace.request && (
                <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 space-y-2 shadow-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-[#2B1D16]">{trace.request.title}</span>
                    <span className={`px-2 py-0.5 rounded text-[11px] font-mono border ${statusBadgeClass(trace.request.status)}`}>
                      {trace.request.status}
                    </span>
                  </div>
                  <div className="text-xs text-[#5C473D] flex flex-wrap gap-3">
                    <span>Zone {trace.request.zone_code}</span>
                    <span>Priority Score: {trace.request.priority_score}</span>
                    <span>Mode: {trace.request.mode}</span>
                  </div>
                </div>
              )}

              <div>
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#5C473D] mb-2.5 flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
                  Why? Ordered Decision Steps
                </h3>
                <div className="space-y-3">
                  {(trace.request?.decision_trace || []).map((step, idx) => (
                    <div key={idx} className="rounded-xl border border-[#E8C9B5] bg-white p-3.5 space-y-2 shadow-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-[#C2410C]">{step.step}</span>
                        <div className="flex items-center gap-1.5">
                          <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-[#FFF4EB] text-[#5C473D] border border-[#E8C9B5] flex items-center gap-1">
                            <Bot className="w-2.5 h-2.5" aria-hidden="true" />
                            {step.mode}
                          </span>
                          <span className="text-[11px] font-mono text-[#5C473D]">
                            conf {Math.round(step.confidence * 100)}%
                          </span>
                        </div>
                      </div>
                      <div className="text-xs font-semibold text-[#2B1D16]">{step.decision}</div>
                      <p className="text-xs text-[#5C473D] leading-relaxed">{step.reasoning}</p>

                      {step.rejected_routes && step.rejected_routes.length > 0 && (
                        <div className="pt-2 border-t border-[#F3DFD2] space-y-1">
                          <div className="text-[11px] font-mono font-semibold text-amber-800">
                            Rejected / Alternative Routes Considered:
                          </div>
                          {step.rejected_routes.map((r, rIdx) => (
                            <div key={rIdx} className="text-[11px] text-[#5C473D] flex items-start gap-1.5">
                              <XCircle className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" aria-hidden="true" />
                              <span>
                                <strong className="text-[#2B1D16]">{r.name}</strong> ({r.level} {r.score}/100): {r.reason}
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
                <h3 className="text-xs font-bold uppercase tracking-wider text-[#5C473D] mb-2.5">
                  Persisted Agent Executions ({trace.executions.length})
                </h3>
                <div className="space-y-2">
                  {trace.executions.map((ex) => (
                    <div key={ex.id} className="rounded-lg border border-[#E8C9B5] bg-[#FFF8F2] p-3 text-xs">
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-mono font-semibold text-[#2B1D16] flex items-center gap-1.5">
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" aria-hidden="true" />
                          {ex.agent_name}
                        </span>
                        <span className="text-[#5C473D] font-mono">
                          {ex.duration_ms} ms · {formatTime(ex.completed_at)}
                        </span>
                      </div>
                      <p className="text-[#5C473D]">{ex.reasoning}</p>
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
