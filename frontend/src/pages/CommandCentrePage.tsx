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
      accent: 'text-rose-800 border-rose-300 bg-rose-100',
    },
    {
      label: 'Emergency Requests',
      value: state.kpis.total_requests,
      icon: AlertTriangle,
      accent: 'text-amber-800 border-amber-300 bg-amber-100',
    },
    {
      label: 'Available Supplies',
      value: state.kpis.available_supplies.toLocaleString(),
      icon: Boxes,
      accent: 'text-[#9A3412] border-[#F4B896] bg-[#FFE8D6]',
    },
    {
      label: 'Available Vehicles',
      value: `${state.kpis.available_vehicles}/${state.kpis.total_vehicles}`,
      icon: Truck,
      accent: 'text-emerald-800 border-emerald-300 bg-emerald-100',
    },
    {
      label: 'Active Deliveries',
      value: state.kpis.active_deliveries,
      icon: Navigation,
      accent: 'text-[#C2410C] border-[#F0CFC0] bg-[#FFF4EB]',
    },
    {
      label: 'Completed Deliveries',
      value: state.kpis.completed_deliveries,
      icon: CheckCircle2,
      accent: 'text-emerald-800 border-emerald-300 bg-emerald-100',
    },
  ];

  return (
    <div className="space-y-4">
      {/* KPI row */}
      <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-3">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div
              key={k.label}
              className="rounded-xl border border-[#E8C9B5] bg-white p-3.5 flex items-center justify-between shadow-xs"
            >
              <div>
                <div className="text-[11px] font-medium text-[#5C473D]">{k.label}</div>
                <div className="text-xl font-bold font-mono text-[#2B1D16] mt-0.5">{k.value}</div>
              </div>
              <div className={`h-9 w-9 rounded-lg border flex items-center justify-center ${k.accent}`} aria-hidden="true">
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
      <section aria-label="Zone Weather Telemetry" className="rounded-xl border border-[#E8C9B5] bg-white p-3.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
          <h2 className="text-xs font-bold uppercase tracking-wider text-[#2B1D16] flex items-center gap-1.5">
            <CloudRain className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
            Zone Weather Telemetry (Open-Meteo / Mock Fallback)
          </h2>
          <span className="text-[11px] text-[#5C473D]">
            Weather hazard is distinct from simulated flood-zone road closures.
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-2.5">
          {state.weather.map((w) => (
            <div key={w.zone_code} className="rounded-lg border border-[#F0CFC0] bg-[#FFF8F2] p-2.5 text-xs space-y-1">
              <div className="flex items-center justify-between gap-1">
                <span className="font-semibold text-[#2B1D16] truncate">{w.location}</span>
                <span className="text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded bg-white border border-[#E8C9B5] text-[#4A352B] shrink-0">
                  {w.source}
                </span>
              </div>
              <div className="text-[#5C473D] font-mono text-[11px]">
                {w.temperature}°C · {w.precipitation} mm/h · {w.wind_speed} km/h
              </div>
              <div className="text-[10px] font-mono font-semibold text-[#9A3412]">Hazard: {w.hazard_level}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Analytics */}
      <AnalyticsCharts state={state} />
    </div>
  );
}
