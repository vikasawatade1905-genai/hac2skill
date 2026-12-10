import { memo } from 'react';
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

export const AnalyticsCharts = memo(function AnalyticsCharts({ state }: { state: DashboardState }) {
  const warehouseData = state.warehouses.map((w) => ({
    name: w.id.replace('WH-', ''),
    available: w.total_available,
    reserved: w.items.reduce((acc, i) => acc + i.reserved, 0),
  }));

  const vehicleStatusCounts = ['IDLE', 'EN_ROUTE', 'ASSIGNED', 'UNAVAILABLE']
    .map((st) => ({
      name: st,
      value: state.vehicles.filter((v) => v.status === st).length,
    }))
    .filter((d) => d.value > 0);

  const priorityData = ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((sev) => ({
    name: sev,
    count: state.requests.filter((r) => r.severity === sev).length,
  }));

  const COLORS = ['#059669', '#d95d39', '#d97706', '#e11d48'];

  return (
    <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
      <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 flex flex-col justify-between shadow-xs">
        <div>
          <div className="text-xs font-bold uppercase tracking-wider text-[#C2410C] flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5" aria-hidden="true" />
            Swarm vs Manual Impact
          </div>
          <div className="mt-3 grid grid-cols-2 gap-3">
            <div className="rounded-lg bg-[#FFF6EE] border border-[#F0CFC0] p-2.5">
              <div className="text-[11px] text-[#5C473D]">Swarm Plan Time</div>
              <div className="text-lg font-bold text-[#C2410C] font-mono">
                {state.impact_metrics.swarm_dispatch_time_sec}s
              </div>
            </div>
            <div className="rounded-lg bg-[#FFF6EE] border border-[#F0CFC0] p-2.5">
              <div className="text-[11px] text-[#5C473D]">Manual Baseline*</div>
              <div className="text-lg font-bold text-[#2B1D16] font-mono">
                {state.impact_metrics.manual_baseline_minutes}m
              </div>
            </div>
            <div className="rounded-lg bg-[#FFF6EE] border border-[#F0CFC0] p-2.5">
              <div className="text-[11px] text-[#5C473D]">Supply Coverage</div>
              <div className="text-lg font-bold text-emerald-800 font-mono">
                {state.impact_metrics.supply_coverage_pct}%
              </div>
            </div>
            <div className="rounded-lg bg-[#FFF6EE] border border-[#F0CFC0] p-2.5">
              <div className="text-[11px] text-[#5C473D]">Risks Rejected</div>
              <div className="text-lg font-bold text-amber-800 font-mono">
                {state.impact_metrics.unsafe_routes_rejected}
              </div>
            </div>
          </div>
        </div>
        <div className="mt-3 text-[10px] text-[#5C473D] flex items-start gap-1">
          <ShieldCheck className="w-3 h-3 shrink-0 mt-0.5 text-[#C2410C]" aria-hidden="true" />
          <span>*{state.impact_metrics.manual_baseline_assumption}</span>
        </div>
      </div>

      <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 shadow-xs">
        <div className="text-xs font-bold uppercase tracking-wider text-[#2B1D16] mb-2">
          Depot Stock Availability
        </div>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={warehouseData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0d9c8" />
              <XAxis dataKey="name" stroke="#5c473d" fontSize={11} />
              <YAxis stroke="#5c473d" fontSize={11} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  borderColor: '#e8c9b5',
                  color: '#2b1d16',
                  fontSize: 12,
                }}
              />
              <Bar dataKey="available" fill="#d95d39" radius={[4, 4, 0, 0]} name="Available" />
              <Bar dataKey="reserved" fill="#f59e0b" radius={[4, 4, 0, 0]} name="Reserved" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 shadow-xs">
        <div className="text-xs font-bold uppercase tracking-wider text-[#2B1D16] mb-2">
          Fleet Utilisation ({state.kpis.total_vehicles} Units)
        </div>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={vehicleStatusCounts}
                dataKey="value"
                nameKey="name"
                innerRadius={36}
                outerRadius={62}
                paddingAngle={3}
              >
                {vehicleStatusCounts.map((_, index) => (
                  <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  borderColor: '#e8c9b5',
                  color: '#2b1d16',
                  fontSize: 12,
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 shadow-xs">
        <div className="text-xs font-bold uppercase tracking-wider text-[#2B1D16] mb-2">
          Request Priority Breakdown
        </div>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={priorityData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0d9c8" />
              <XAxis dataKey="name" stroke="#5c473d" fontSize={10} />
              <YAxis allowDecimals={false} stroke="#5c473d" fontSize={11} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  borderColor: '#e8c9b5',
                  color: '#2b1d16',
                  fontSize: 12,
                }}
              />
              <Bar dataKey="count" fill="#059669" radius={[4, 4, 0, 0]} name="Requests" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
});
