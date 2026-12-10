import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Clock, ShieldCheck } from 'lucide-react';
import type { DashboardState } from '../types';

export function AnalyticsCharts({ state }: { state: DashboardState }) {
  const warehouseData = state.warehouses.map((w) => ({
    name: w.id.replace('WH-', ''),
    available: w.total_available,
    reserved: w.items.reduce((acc, i) => acc + i.reserved, 0),
  }));

  const vehicleStatusCounts = ['IDLE', 'EN_ROUTE', 'ASSIGNED', 'UNAVAILABLE'].map((st) => ({
    name: st,
    value: state.vehicles.filter((v) => v.status === st).length,
  })).filter((d) => d.value > 0);

  const priorityData = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((sev) => ({
    name: sev,
    count: state.requests.filter((r) => r.severity === sev).length,
  }));

  const COLORS = ['#10b981', '#06b6d4', '#f59e0b', '#ef4444'];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-4 flex flex-col justify-between">
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-cyan-400 flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5" />
            Swarm vs Manual Impact
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <div className="rounded-lg bg-slate-900/80 border border-slate-800 p-2.5">
              <div className="text-[11px] text-slate-400">Swarm Plan Time</div>
              <div className="text-lg font-bold text-cyan-300 font-mono">
                {state.impact_metrics.swarm_dispatch_time_sec}s
              </div>
            </div>
            <div className="rounded-lg bg-slate-900/80 border border-slate-800 p-2.5">
              <div className="text-[11px] text-slate-400">Manual Baseline*</div>
              <div className="text-lg font-bold text-slate-300 font-mono">
                {state.impact_metrics.manual_baseline_minutes}m
              </div>
            </div>
            <div className="rounded-lg bg-slate-900/80 border border-slate-800 p-2.5">
              <div className="text-[11px] text-slate-400">Supply Coverage</div>
              <div className="text-lg font-bold text-emerald-300 font-mono">
                {state.impact_metrics.supply_coverage_pct}%
              </div>
            </div>
            <div className="rounded-lg bg-slate-900/80 border border-slate-800 p-2.5">
              <div className="text-[11px] text-slate-400">Risks Rejected</div>
              <div className="text-lg font-bold text-amber-300 font-mono">
                {state.impact_metrics.unsafe_routes_rejected}
              </div>
            </div>
          </div>
        </div>
        <div className="mt-3 text-[10px] text-slate-300 flex items-start gap-1">
          <ShieldCheck className="w-3 h-3 shrink-0 mt-0.5 text-slate-300" aria-hidden="true" />
          <span>*{state.impact_metrics.manual_baseline_assumption}</span>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-4">
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">
          Depot Stock Availability
        </div>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={warehouseData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
              <YAxis stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              <Bar dataKey="available" fill="#06b6d4" radius={[4, 4, 0, 0]} name="Available" />
              <Bar dataKey="reserved" fill="#f59e0b" radius={[4, 4, 0, 0]} name="Reserved" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-4">
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">
          Fleet Utilisation ({state.kpis.total_vehicles} Units)
        </div>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={vehicleStatusCounts} dataKey="value" nameKey="name" innerRadius={36} outerRadius={62} paddingAngle={3}>
                {vehicleStatusCounts.map((_, index) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-4">
        <div className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2">
          Request Priority Breakdown
        </div>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={priorityData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="name" stroke="#94a3b8" fontSize={10} />
              <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
              <Bar dataKey="count" fill="#10b981" radius={[4, 4, 0, 0]} name="Requests" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
