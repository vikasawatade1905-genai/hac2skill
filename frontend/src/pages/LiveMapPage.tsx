import { useState } from 'react';
import { AlertOctagon, PlusCircle } from 'lucide-react';
import { api } from '../services/api';
import type { DashboardState } from '../types';
import { MapView } from '../components/MapView';
import { severityBadgeClass } from '../utils/format';

interface LiveMapPageProps {
  state: DashboardState;
  recentRerouteRouteIds: { oldId?: string; newId?: string } | null;
  onRefresh: () => void;
}

export function LiveMapPage({ state, recentRerouteRouteIds, onRefresh }: LiveMapPageProps) {
  const [injecting, setInjecting] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const handleInjectClosureOnActive = async () => {
    setInjecting(true);
    setMsg(null);
    try {
      // Target midpoint of first active EN_ROUTE leg if available, else Hoodi flyover
      const activeLeg = state.deliveries.flatMap((d) => d.legs).find((l) => l.status === 'EN_ROUTE' || l.status === 'REROUTED');
      let lat = 13.022;
      let lon = 77.752;
      if (activeLeg?.route?.geometry && activeLeg.route.geometry.length >= 2) {
        const midIdx = Math.min(
          activeLeg.route.geometry.length - 1,
          Math.max(1, Math.floor(activeLeg.route.geometry.length * 0.65))
        );
        lat = activeLeg.route.geometry[midIdx][0];
        lon = activeLeg.route.geometry[midIdx][1];
      }

      const res = await api.createHazard({
        name: `Injected Emergency Road Closure (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
        hazard_type: 'CLOSURE',
        severity: 'CRITICAL',
        geometry: [
          [lat - 0.002, lon - 0.004],
          [lat + 0.002, lon + 0.004],
        ],
        lat,
        lon,
        radius_km: 0.55,
        description: 'Live injected road closure testing autonomous MonitoringAgent reroute.',
      });
      setMsg(`Closure ${res.id} registered — triggered ${res.reroutes_triggered.length} autonomous reroute(s).`);
      onRefresh();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : 'Failed to inject hazard');
    } finally {
      setInjecting(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-100">Live Bengaluru Disaster &amp; Logistics Map</h2>
          <p className="text-xs text-slate-400">
            Simulated flood polygons, road closures, depots, shelters, and real-time server-driven vehicle telemetry.
          </p>
        </div>
        <button
          type="button"
          onClick={handleInjectClosureOnActive}
          disabled={injecting}
          className="px-3 py-2 rounded-lg text-xs font-semibold bg-red-500/20 hover:bg-red-500/30 text-red-200 border border-red-500/50 cursor-pointer flex items-center gap-1.5 disabled:opacity-50"
        >
          <PlusCircle className="w-4 h-4" aria-hidden="true" />
          {injecting ? 'Injecting...' : 'Inject Road Closure (Test Reroute)'}
        </button>
      </div>

      {msg && (
        <div role="status" aria-live="polite" className="rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3.5 py-2 text-xs text-cyan-200">
          {msg}
        </div>
      )}

      <MapView state={state} recentRerouteRouteIds={recentRerouteRouteIds} heightClass="h-[560px]" />

      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-3 flex items-center gap-1.5">
          <AlertOctagon className="w-4 h-4 text-amber-400" />
          Active Hazards &amp; Road Closures ({state.hazards.length})
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {state.hazards.map((h) => (
            <div key={h.id} className="rounded-lg border border-slate-800 bg-slate-900/60 p-3 text-xs space-y-1">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-slate-200">{h.name}</span>
                <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono border ${severityBadgeClass(h.severity)}`}>
                  {h.hazard_type}
                </span>
              </div>
              <p className="text-slate-400">{h.description}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
