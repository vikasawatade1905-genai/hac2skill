import { useMemo, useState } from 'react';
import { AlertTriangle, Boxes } from 'lucide-react';
import type { DashboardState } from '../types';
import { categoryLabel } from '../utils/format';

export function InventoryPage({ state }: { state: DashboardState }) {
  const [whFilter, setWhFilter] = useState('ALL');
  const [catFilter, setCatFilter] = useState('ALL');

  const items = useMemo(
    () =>
      state.inventory.filter(
        (i) => (whFilter === 'ALL' || i.warehouse_id === whFilter) && (catFilter === 'ALL' || i.category === catFilter)
      ),
    [state.inventory, whFilter, catFilter]
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-bold text-[#2B1D16]">Warehouse Inventory &amp; Atomic Reservations</h2>
          <p className="text-xs text-[#5C473D]">
            Live Bengaluru &amp; Hyderabad depot stock. Reservations are locked transactionally via SQLite BEGIN IMMEDIATE.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <select
            value={whFilter}
            onChange={(e) => setWhFilter(e.target.value)}
            aria-label="Filter by warehouse"
            className="bg-white border border-[#E8C9B5] rounded-lg px-2.5 py-1.5 text-[#2B1D16]"
          >
            <option value="ALL">All Depots</option>
            {state.warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
          <select
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            aria-label="Filter by category"
            className="bg-white border border-[#E8C9B5] rounded-lg px-2.5 py-1.5 text-[#2B1D16]"
          >
            <option value="ALL">All Categories</option>
            {['drinking_water', 'food_packets', 'medical_kits', 'emergency_medicines', 'blankets', 'fuel'].map((c) => (
              <option key={c} value={c}>
                {categoryLabel(c)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
        {state.warehouses.map((w) => (
          <div key={w.id} className="rounded-xl border border-[#E8C9B5] bg-white p-4 space-y-1 shadow-xs">
            <div className="flex items-center justify-between">
              <span className="font-mono font-semibold text-xs text-[#C2410C]">{w.id}</span>
              <span className="text-[11px] font-mono text-[#5C473D]">Zone {w.zone_code}</span>
            </div>
            <div className="font-semibold text-sm text-[#2B1D16]">{w.name}</div>
            <div className="text-xs text-[#5C473D] font-mono">
              Available: <strong className="text-emerald-800">{w.total_available.toLocaleString()}</strong> units
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-[#E8C9B5] bg-white overflow-x-auto shadow-xs">
        <table className="w-full text-left text-xs">
          <caption className="sr-only">Warehouse Inventory Stock and Reservations</caption>
          <thead className="border-b border-[#F0CFC0] bg-[#FFF6EE] text-[#4A352B] uppercase font-mono text-[11px]">
            <tr>
              <th scope="col" className="px-4 py-3">Depot</th>
              <th scope="col" className="px-4 py-3">Category</th>
              <th scope="col" className="px-4 py-3">Item</th>
              <th scope="col" className="px-4 py-3 text-right">On Hand</th>
              <th scope="col" className="px-4 py-3 text-right">Reserved</th>
              <th scope="col" className="px-4 py-3 text-right">Available</th>
              <th scope="col" className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#F5E4D8]">
            {items.map((item) => (
              <tr key={item.id} className="hover:bg-[#FFF9F4]">
                <td className="px-4 py-2.5 font-mono font-semibold text-[#C2410C]">{item.warehouse_id}</td>
                <td className="px-4 py-2.5 text-[#5C473D]">{categoryLabel(item.category)}</td>
                <td className="px-4 py-2.5 text-[#2B1D16] flex items-center gap-1.5">
                  <Boxes className="w-3.5 h-3.5 text-[#8C6A5B]" aria-hidden="true" />
                  {item.item_name}
                </td>
                <td className="px-4 py-2.5 text-right font-mono text-[#2B1D16]">{item.on_hand}</td>
                <td className="px-4 py-2.5 text-right font-mono text-amber-800">{item.reserved}</td>
                <td className="px-4 py-2.5 text-right font-mono font-bold text-emerald-800">{item.available}</td>
                <td className="px-4 py-2.5">
                  {item.is_low ? (
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-rose-100 text-rose-900 border border-rose-300 inline-flex items-center gap-1">
                      <AlertTriangle className="w-3 h-3" aria-hidden="true" />
                      LOW (&le;{item.min_threshold})
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-100 text-emerald-900 border border-emerald-300">
                      HEALTHY
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
