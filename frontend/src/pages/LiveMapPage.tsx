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
      const activeLeg = state.deliveries
        .flatMap((d) => d.legs)
        .find((l) => l.status === 'EN_ROUTE' || l.status === 'REROUTED');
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
          <h2 className="text-base font-bold text-[#2B1D16]">Live Bengaluru &amp; Hyderabad Disaster Map</h2>
          <p className="text-xs text-[#5C473D]">
            Simulated flood polygons, road closures, depots, shelters, and real-time server-driven vehicle telemetry.
          </p>
        </div>
        <button
          type="button"
          onClick={handleInjectClosureOnActive}
          disabled={injecting}
          className="px-3.5 py-2 rounded-lg text-xs font-semibold bg-rose-100 hover:bg-rose-200/80 text-rose-900 border border-rose-300 cursor-pointer flex items-center gap-1.5 disabled:opacity-50"
        >
          <PlusCircle className="w-4 h-4" aria-hidden="true" />
          {injecting ? 'Injecting...' : 'Inject Road Closure (Test Reroute)'}
        </button>
      </div>

      {msg && (
        <div role="status" aria-live="polite" className="rounded-lg border border-[#EAA582] bg-[#FFE8D6] px-3.5 py-2 text-xs font-medium text-[#9A3412]">
          {msg}
        </div>
      )}

      <MapView state={state} recentRerouteRouteIds={recentRerouteRouteIds} heightClass="h-[560px]" />

      <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 shadow-xs">
        <h3 className="text-xs font-bold uppercase tracking-wider text-[#2B1D16] mb-3 flex items-center gap-1.5">
          <AlertOctagon className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
          Active Hazards &amp; Road Closures ({state.hazards.length})
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {state.hazards.map((h) => (
            <div key={h.id} className="rounded-lg border border-[#F0CFC0] bg-[#FFF8F2] p-3 text-xs space-y-1">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-[#2B1D16]">{h.name}</span>
                <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono border ${severityBadgeClass(h.severity)}`}>
                  {h.hazard_type}
                </span>
              </div>
              <p className="text-[#5C473D]">{h.description}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
