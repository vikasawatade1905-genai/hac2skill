import { useState } from 'react';
import { Truck, Wrench } from 'lucide-react';
import { api } from '../services/api';
import type { DashboardState } from '../types';
import { categoryLabel, statusBadgeClass } from '../utils/format';

export function FleetPage({ state, onRefresh }: { state: DashboardState; onRefresh: () => void }) {
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [msg, setMsg] = useState<string | null>(null);

  const vehicles = state.vehicles.filter((v) => statusFilter === 'ALL' || v.status === statusFilter);

  const handleBreakdown = async (vehicleId: string) => {
    try {
      const res = await api.triggerBreakdown(vehicleId);
      setMsg(
        res.reassigned_to
          ? `Simulated breakdown for ${vehicleId}: FleetAgent automatically reassigned leg to ${res.reassigned_to}.`
          : `Vehicle ${vehicleId} marked UNAVAILABLE.`
      );
      onRefresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : 'Failed to simulate breakdown');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-100">Fleet Management ({state.vehicles.length} Response Vehicles)</h2>
          <p className="text-xs text-slate-400">
            Server-side GPS simulation with exclusive order locking and automatic breakdown recovery.
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter vehicles by status"
          className="bg-slate-900 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-200"
        >
          <option value="ALL">All Statuses</option>
          {['IDLE', 'ASSIGNED', 'EN_ROUTE', 'UNAVAILABLE'].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      {msg && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5">
        {vehicles.map((v) => (
          <div key={v.id} className="rounded-xl border border-slate-800 bg-[#0d1424] p-4 space-y-3 flex flex-col justify-between">
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-slate-100 flex items-center gap-1.5">
                  <Truck className="w-4 h-4 text-cyan-400" />
                  {v.name}
                </span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-mono border ${statusBadgeClass(v.status)}`}>
                  {v.status}
                </span>
              </div>
              <div className="text-xs font-mono text-slate-400">
                {v.id} · {v.callsign} · {v.vehicle_type}
              </div>
              <div className="text-xs text-slate-300">
                Capacity: <span className="font-mono">{v.capacity_units}</span> units · Speed:{' '}
                <span className="font-mono">{v.speed_kmh} km/h</span>
              </div>
              <div className="text-[11px] font-mono text-slate-400">
                GPS: {v.current_lat.toFixed(4)}, {v.current_lon.toFixed(4)} · Depot: {v.home_warehouse_id}
              </div>
              <div className="flex flex-wrap gap-1 pt-1">
                {v.cargo_compatibility.map((c) => (
                  <span key={c} className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-[10px] text-slate-400">
                    {categoryLabel(c)}
                  </span>
                ))}
              </div>
            </div>

            {v.status === 'EN_ROUTE' && (
              <button
                type="button"
                onClick={() => handleBreakdown(v.id)}
                className="w-full py-1.5 rounded-lg text-xs font-medium bg-red-500/15 hover:bg-red-500/25 text-red-200 border border-red-500/40 cursor-pointer flex items-center justify-center gap-1.5"
              >
                <Wrench className="w-3.5 h-3.5" aria-hidden="true" />
                Simulate Breakdown (P2)
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
