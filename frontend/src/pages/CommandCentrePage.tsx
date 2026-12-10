import { AlertTriangle, Boxes, CheckCircle2, CloudRain, Navigation, Siren, Truck } from 'lucide-react';
import type { DashboardState } from '../types';
import { ActivityFeed } from '../components/ActivityFeed';
import { AnalyticsCharts } from '../components/AnalyticsCharts';
import { MapView } from '../components/MapView';

interface CommandCentrePageProps {
  state: DashboardState;
  recentRerouteRouteIds: { oldId?: string; newId?: string } | null;
  onInspectOperation: (opId: string) => void;
}

export function CommandCentrePage({
  state,
  recentRerouteRouteIds,
  onInspectOperation,
}: CommandCentrePageProps) {
  const kpis = [
    {
      label: 'Active Disasters',
      value: state.kpis.active_disasters,
      icon: Siren,
      accent: 'text-red-400 border-red-500/30 bg-red-500/10',
    },
    {
      label: 'Emergency Requests',
      value: state.kpis.total_requests,
      icon: AlertTriangle,
      accent: 'text-amber-400 border-amber-500/30 bg-amber-500/10',
    },
    {
      label: 'Available Supplies',
      value: state.kpis.available_supplies.toLocaleString(),
      icon: Boxes,
      accent: 'text-cyan-400 border-cyan-500/30 bg-cyan-500/10',
    },
    {
      label: 'Available Vehicles',
      value: `${state.kpis.available_vehicles}/${state.kpis.total_vehicles}`,
      icon: Truck,
      accent: 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10',
    },
    {
      label: 'Active Deliveries',
      value: state.kpis.active_deliveries,
      icon: Navigation,
      accent: 'text-cyan-300 border-cyan-500/30 bg-cyan-500/10',
    },
    {
      label: 'Completed Deliveries',
      value: state.kpis.completed_deliveries,
      icon: CheckCircle2,
      accent: 'text-emerald-300 border-emerald-500/30 bg-emerald-500/10',
    },
  ];

  return (
    <div className="space-y-4">
      {/* KPI row */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="rounded-xl border border-slate-800 bg-[#0d1424] p-3.5 flex items-center justify-between">
              <div>
                <div className="text-[11px] text-slate-400">{k.label}</div>
                <div className="text-xl font-bold font-mono text-slate-100 mt-0.5">{k.value}</div>
              </div>
              <div className={`h-9 w-9 rounded-lg border flex items-center justify-center ${k.accent}`}>
                <Icon className="w-4 h-4" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Map + Live Activity Feed */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <div className="xl:col-span-8">
          <MapView state={state} recentRerouteRouteIds={recentRerouteRouteIds} heightClass="h-[440px]" />
        </div>
        <div className="xl:col-span-4 h-[440px]">
          <ActivityFeed events={state.events} onInspectOperation={onInspectOperation} compact />
        </div>
      </div>

      {/* Weather Strip */}
      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-3.5">
        <div className="flex items-center justify-between mb-2.5">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200 flex items-center gap-1.5">
            <CloudRain className="w-4 h-4 text-cyan-400" aria-hidden="true" />
            Zone Weather Telemetry (Open-Meteo / Mock Fallback)
          </h2>
          <span className="text-[11px] text-slate-300">
            Weather hazard is distinct from simulated flood-zone road closures.
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
          {state.weather.map((w) => (
            <div key={w.zone_code} className="rounded-lg border border-slate-800 bg-slate-900/60 p-2.5 text-xs space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-200">{w.location}</span>
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                  {w.source}
                </span>
              </div>
              <div className="text-slate-400 font-mono text-[11px]">
                {w.temperature}°C · {w.precipitation} mm/h · {w.wind_speed} km/h
              </div>
              <div className="text-[10px] font-mono text-amber-300">Hazard: {w.hazard_level}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Analytics */}
      <AnalyticsCharts state={state} />
    </div>
  );
}
