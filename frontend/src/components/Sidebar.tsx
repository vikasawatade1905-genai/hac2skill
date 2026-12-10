import {
  AlertTriangle,
  Bell,
  Boxes,
  Cpu,
  LayoutDashboard,
  Map,
  Navigation,
  Settings,
  Truck,
} from 'lucide-react';

export type PageId =
  | 'command'
  | 'map'
  | 'swarm'
  | 'requests'
  | 'inventory'
  | 'fleet'
  | 'deliveries'
  | 'alerts'
  | 'settings';

interface SidebarProps {
  activePage: PageId;
  onSelect: (page: PageId) => void;
  unackAlerts: number;
  pendingRequests: number;
}

const NAV_ITEMS: Array<{ id: PageId; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'command', label: 'Command Centre', icon: LayoutDashboard },
  { id: 'map', label: 'Live Disaster Map', icon: Map },
  { id: 'swarm', label: 'AI Agent Swarm', icon: Cpu },
  { id: 'requests', label: 'Emergency Requests', icon: AlertTriangle },
  { id: 'inventory', label: 'Warehouse Inventory', icon: Boxes },
  { id: 'fleet', label: 'Fleet Management', icon: Truck },
  { id: 'deliveries', label: 'Delivery Operations', icon: Navigation },
  { id: 'alerts', label: 'Alerts & Notifications', icon: Bell },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function Sidebar({ activePage, onSelect, unackAlerts, pendingRequests }: SidebarProps) {
  return (
    <aside className="w-56 border-r border-slate-800/90 bg-[#090e1a] flex flex-col justify-between shrink-0">
      <nav aria-label="Primary Navigation" className="p-2.5 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activePage === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelect(item.id)}
              aria-current={active ? 'page' : undefined}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition cursor-pointer ${
                active
                  ? 'bg-cyan-500/15 text-cyan-200 border border-cyan-500/40'
                  : 'text-slate-300 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent'
              }`}
            >
              <span className="flex items-center gap-2.5 truncate">
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span className="truncate">{item.label}</span>
              </span>
              {item.id === 'alerts' && unackAlerts > 0 && (
                <span
                  aria-label={`${unackAlerts} unacknowledged alerts`}
                  className="px-1.5 py-0.5 rounded-full text-[10px] font-mono bg-red-500/20 text-red-200 border border-red-500/40"
                >
                  {unackAlerts}
                </span>
              )}
              {item.id === 'requests' && pendingRequests > 0 && (
                <span
                  aria-label={`${pendingRequests} pending requests`}
                  className="px-1.5 py-0.5 rounded-full text-[10px] font-mono bg-amber-500/20 text-amber-200 border border-amber-500/40"
                >
                  {pendingRequests}
                </span>
              )}
            </button>
          );
        })}
      </nav>
      <div className="p-3 border-t border-slate-800/80 text-[11px] text-slate-400 space-y-1">
        <div className="font-mono text-slate-300">PROPOSE → VALIDATE → COMMIT</div>
        <div>Deterministic Python validators enforce all safety &amp; stock invariants.</div>
      </div>
    </aside>
  );
}
