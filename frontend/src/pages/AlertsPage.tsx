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
        <h2 className="text-base font-semibold text-slate-100">Alerts &amp; Notifications</h2>
        <p className="text-xs text-slate-400">
          Real-time safety warnings, low-stock notices, blocked-route pauses, and delivery confirmations.
        </p>
      </div>

      {state.alerts.length === 0 ? (
        <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-8 text-center text-xs text-slate-500">
          No alerts generated yet.
        </div>
      ) : (
        <div className="space-y-2.5">
          {state.alerts.map((al) => (
            <div
              key={al.id}
              className={`rounded-xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                al.acknowledged
                  ? 'border-slate-800 bg-[#0b101d] opacity-70'
                  : 'border-slate-700 bg-[#0d1424]'
              }`}
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Bell className="w-4 h-4 text-amber-400" />
                  <span className="font-semibold text-sm text-slate-100">{al.title}</span>
                  <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${severityBadgeClass(al.severity)}`}>
                    {al.severity}
                  </span>
                  <span className="text-[11px] font-mono text-slate-400">
                    {al.source_agent} · {formatTime(al.created_at)}
                  </span>
                </div>
                <p className="text-xs text-slate-300">{al.message}</p>
              </div>
              {!al.acknowledged ? (
                <button
                  type="button"
                  onClick={() => handleAck(al.id)}
                  className="px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/25 cursor-pointer flex items-center gap-1 shrink-0"
                >
                  <CheckCheck className="w-3.5 h-3.5" aria-hidden="true" />
                  Acknowledge
                </button>
              ) : (
                <span className="text-[11px] font-mono text-emerald-400 shrink-0">ACKNOWLEDGED</span>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
