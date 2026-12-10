import { Check, HelpCircle, Navigation, X } from 'lucide-react';
import { api } from '../services/api';
import type { DashboardState } from '../types';
import { categoryLabel, formatTime, statusBadgeClass } from '../utils/format';

interface DeliveriesPageProps {
  state: DashboardState;
  onRefresh: () => void;
  onInspectOperation: (opId: string) => void;
}

export function DeliveriesPage({ state, onRefresh, onInspectOperation }: DeliveriesPageProps) {
  const handleApprove = async (reqId: string) => {
    await api.approveRequest(reqId);
    onRefresh();
  };
  const handleReject = async (reqId: string) => {
    await api.rejectRequest(reqId);
    onRefresh();
  };

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-bold text-[#2B1D16]">Delivery Operations &amp; Multi-Depot Shipment Legs</h2>
        <p className="text-xs text-[#5C473D]">
          Real-time tracking of dispatched relief orders, route safety scores, and leg progress.
        </p>
      </div>

      {state.deliveries.length === 0 ? (
        <div className="rounded-xl border border-[#E8C9B5] bg-white p-8 text-center text-xs text-[#5C473D] shadow-xs">
          No delivery orders yet. Start the simulation or create an emergency request.
        </div>
      ) : (
        <div className="space-y-4">
          {state.deliveries.map((order) => (
            <div key={order.id} className="rounded-xl border border-[#E8C9B5] bg-white p-4 space-y-3 shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <Navigation className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
                  <span className="font-mono font-bold text-sm text-[#2B1D16]">{order.id}</span>
                  <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-semibold border ${statusBadgeClass(order.status)}`}>
                    {order.status}
                  </span>
                  <span className="text-xs font-mono text-[#5C473D]">OP: {order.operation_id}</span>
                </div>

                <div className="flex items-center gap-2">
                  {order.status === 'PENDING_APPROVAL' && (
                    <>
                      <button
                        type="button"
                        onClick={() => handleApprove(order.request_id)}
                        className="px-2.5 py-1 rounded text-xs font-semibold bg-emerald-100 text-emerald-900 border border-emerald-300 cursor-pointer flex items-center gap-1"
                      >
                        <Check className="w-3.5 h-3.5" aria-hidden="true" />
                        Approve Dispatch
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReject(order.request_id)}
                        className="px-2.5 py-1 rounded text-xs font-semibold bg-rose-100 text-rose-900 border border-rose-300 cursor-pointer flex items-center gap-1"
                      >
                        <X className="w-3.5 h-3.5" aria-hidden="true" />
                        Reject
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    onClick={() => onInspectOperation(order.operation_id)}
                    className="px-2.5 py-1 rounded text-xs font-semibold bg-[#FFE8D6] text-[#9A3412] border border-[#EAA582] cursor-pointer flex items-center gap-1"
                  >
                    <HelpCircle className="w-3.5 h-3.5" aria-hidden="true" />
                    Why?
                  </button>
                </div>
              </div>

              <div className="text-xs text-[#5C473D]">
                Created: {formatTime(order.created_at)} · Completed: {formatTime(order.completed_at)} · Est. Total ETA:{' '}
                <span className="font-mono font-semibold text-[#2B1D16]">{order.total_eta_minutes} min</span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {order.legs.map((leg) => (
                  <div key={leg.id} className="rounded-lg border border-[#F0CFC0] bg-[#FFF8F2] p-3 text-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-[#C2410C]">
                        {leg.warehouse_id} → Zone {leg.destination_zone} ({leg.vehicle_id})
                      </span>
                      <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono font-semibold border ${statusBadgeClass(leg.status)}`}>
                        {leg.status}
                      </span>
                    </div>

                    <div
                      role="progressbar"
                      aria-label={`Delivery progress for ${leg.vehicle_id}`}
                      aria-valuenow={Math.round(leg.progress_pct)}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      className="w-full bg-[#F2D9C9] rounded-full h-2 overflow-hidden"
                    >
                      <div
                        className="bg-[#D95D39] h-2 transition-all duration-300"
                        style={{ width: `${Math.min(100, leg.progress_pct)}%` }}
                      />
                    </div>

                    <div className="flex items-center justify-between font-mono text-[11px] text-[#5C473D]">
                      <span>Progress: {leg.progress_pct}%</span>
                      <span>ETA: {leg.eta_minutes} min</span>
                      {leg.route && (
                        <span className={`px-1.5 py-0.5 rounded border font-semibold ${statusBadgeClass(leg.route.safety_level)}`}>
                          Route {leg.route.safety_score}/100
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {Object.entries(leg.items).map(([k, qty]) => (
                        <span key={k} className="px-2 py-0.5 rounded bg-white border border-[#E8C9B5] text-[11px] text-[#2B1D16]">
                          {categoryLabel(k)}: <strong>{qty}</strong>
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
