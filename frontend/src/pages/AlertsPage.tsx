import { Bell, CheckCheck } from 'lucide-react';
import { api } from '../services/api';
import type { DashboardState } from '../types';
import { formatTime, severityBadgeClass } from '../utils/format';

export function AlertsPage({ state, onRefresh }: { state: DashboardState; onRefresh: () => void }) {
  const handleAck = async (id: string) => {
    await api.ackAlert(id);
    onRefresh();
  };

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-base font-bold text-[#2B1D16]">Alerts &amp; Notifications</h2>
        <p className="text-xs text-[#5C473D]">
          Real-time safety warnings, low-stock notices, blocked-route pauses, and delivery confirmations.
        </p>
      </div>

      {state.alerts.length === 0 ? (
        <div className="rounded-xl border border-[#E8C9B5] bg-white p-8 text-center text-xs text-[#5C473D] shadow-xs">
          No alerts generated yet.
        </div>
      ) : (
        <div className="space-y-2.5">
          {state.alerts.map((al) => (
            <div
              key={al.id}
              className={`rounded-xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xs ${
                al.acknowledged
                  ? 'border-[#F0CFC0] bg-[#FFF8F2] opacity-75'
                  : 'border-[#E8C9B5] bg-white'
              }`}
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Bell className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
                  <span className="font-bold text-sm text-[#2B1D16]">{al.title}</span>
                  <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-semibold border ${severityBadgeClass(al.severity)}`}>
                    {al.severity}
                  </span>
                  <span className="text-[11px] font-mono text-[#5C473D]">
                    {al.source_agent} · {formatTime(al.created_at)}
                  </span>
                </div>
                <p className="text-xs text-[#2B1D16]">{al.message}</p>
              </div>
              {!al.acknowledged ? (
                <button
                  type="button"
                  onClick={() => handleAck(al.id)}
                  className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-100 text-emerald-900 border border-emerald-300 hover:bg-emerald-200/70 cursor-pointer flex items-center gap-1 shrink-0"
                >
                  <CheckCheck className="w-3.5 h-3.5" aria-hidden="true" />
                  Acknowledge
                </button>
              ) : (
                <span className="text-[11px] font-mono font-semibold text-emerald-800 shrink-0">ACKNOWLEDGED</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
