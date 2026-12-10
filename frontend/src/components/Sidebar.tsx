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
    <aside className="w-56 border-r border-[#F0CFC0] bg-[#FFF7F0] flex flex-col justify-between shrink-0">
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
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold transition cursor-pointer ${
                active
                  ? 'bg-[#FFE3D0] text-[#9A3412] border border-[#EAA582] shadow-xs'
                  : 'text-[#5C473D] hover:text-[#2B1D16] hover:bg-[#FFF0E5] border border-transparent'
              }`}
            >
              <span className="flex items-center gap-2.5 truncate">
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span className="truncate">{item.label}</span>
              </span>
              {item.id === 'alerts' && unackAlerts > 0 && (
                <span
                  aria-label={`${unackAlerts} unacknowledged alerts`}
                  className="px-1.5 py-0.5 rounded-full text-[10px] font-mono bg-rose-100 text-rose-900 border border-rose-300"
                >
                  {unackAlerts}
                </span>
              )}
              {item.id === 'requests' && pendingRequests > 0 && (
                <span
                  aria-label={`${pendingRequests} pending requests`}
                  className="px-1.5 py-0.5 rounded-full text-[10px] font-mono bg-amber-100 text-amber-900 border border-amber-300"
                >
                  {pendingRequests}
                </span>
              )}
            </button>
          );
        })}
      </nav>
      <div className="p-3 border-t border-[#F0CFC0] text-[11px] text-[#5C473D] space-y-1 bg-[#FFF4EB]">
        <div className="font-mono font-semibold text-[#9A3412]">PROPOSE → VALIDATE → COMMIT</div>
        <div>Deterministic Python validators enforce all safety &amp; stock invariants.</div>
      </div>
    </aside>
  );
}
