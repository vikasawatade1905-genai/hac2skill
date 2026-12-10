import { useEffect, useState } from 'react';
import { CircleMarker, MapContainer, Polygon, Polyline, Popup, TileLayer, Tooltip, useMap } from 'react-leaflet';
import { Layers } from 'lucide-react';
import type { DashboardState } from '../types';

interface MapViewProps {
  state: DashboardState;
  recentRerouteRouteIds?: { oldId?: string; newId?: string } | null;
  heightClass?: string;
}

const CITY_VIEWS: Record<'bengaluru' | 'hyderabad' | 'all', { center: [number, number]; zoom: number; label: string }> = {
  bengaluru: { center: [12.9716, 77.645], zoom: 11, label: 'Bengaluru' },
  hyderabad: { center: [17.4065, 78.45], zoom: 11, label: 'Hyderabad' },
  all: { center: [15.2, 78.0], zoom: 6, label: 'BLR + HYD' },
};

function MapFlyController({ view }: { view: 'bengaluru' | 'hyderabad' | 'all' }) {
  const map = useMap();
  useEffect(() => {
    const target = CITY_VIEWS[view];
    map.flyTo(target.center, target.zoom, { duration: 0.7 });
  }, [map, view]);
  return null;
}

export function MapView({ state, recentRerouteRouteIds, heightClass = 'h-[430px]' }: MapViewProps) {
  const [cityView, setCityView] = useState<'bengaluru' | 'hyderabad' | 'all'>('bengaluru');
  const [showFloods, setShowFloods] = useState(true);
  const [showClosures, setShowClosures] = useState(true);
  const [showShelters, setShowShelters] = useState(true);
  const [showRejectedRoutes, setShowRejectedRoutes] = useState(true);

  const selectedRoutes = state.routes.filter((r) => r.is_selected);
  const rejectedRoutes = state.routes.filter((r) => !r.is_selected);

  const routeColor = (level: string) => {
    if (level === 'GREEN') return '#10b981';
    if (level === 'AMBER') return '#f59e0b';
    return '#ef4444';
  };

  const vehicleColor = (status: string) => {
    if (status === 'EN_ROUTE' || status === 'REROUTED') return '#06b6d4';
    if (status === 'ASSIGNED') return '#f59e0b';
    if (status === 'UNAVAILABLE' || status === 'MAINTENANCE') return '#ef4444';
    return '#10b981';
  };

  return (
    <section
      aria-label="Interactive Disaster Response Map"
      className={`relative rounded-xl border border-slate-800 overflow-hidden bg-[#0b1220] ${heightClass}`}
    >
      {/* City Focus Switcher */}
      <div
        role="group"
        aria-label="Map city focus"
        className="absolute top-3 left-14 z-[400] bg-slate-950/90 backdrop-blur border border-slate-800 rounded-lg p-1 flex items-center gap-1 shadow-xl"
      >
        {(['bengaluru', 'hyderabad', 'all'] as const).map((key) => (
          <button
            key={key}
            type="button"
            aria-pressed={cityView === key}
            onClick={() => setCityView(key)}
            className={`px-2.5 py-1 rounded text-[11px] font-medium cursor-pointer transition ${
              cityView === key
                ? 'bg-cyan-500/25 text-cyan-200 border border-cyan-400/50'
                : 'text-slate-300 hover:text-slate-100 border border-transparent'
            }`}
          >
            {CITY_VIEWS[key].label}
          </button>
        ))}
      </div>

      {/* Layer controls */}
      <fieldset className="absolute top-3 right-3 z-[400] bg-slate-950/90 backdrop-blur border border-slate-800 rounded-lg p-2.5 text-[11px] space-y-1.5 shadow-xl">
        <legend className="sr-only">Toggle map layers</legend>
        <div className="font-semibold text-slate-200 flex items-center gap-1.5 pb-1 border-b border-slate-800">
          <Layers className="w-3.5 h-3.5 text-cyan-400" aria-hidden="true" />
          Map Layers
        </div>
        <label className="flex items-center gap-2 cursor-pointer text-slate-200">
          <input type="checkbox" checked={showFloods} onChange={(e) => setShowFloods(e.target.checked)} className="accent-cyan-400" />
          Flood Polygons (Demo)
        </label>
        <label className="flex items-center gap-2 cursor-pointer text-slate-200">
          <input type="checkbox" checked={showClosures} onChange={(e) => setShowClosures(e.target.checked)} className="accent-red-400" />
          Road Closures (Demo)
        </label>
        <label className="flex items-center gap-2 cursor-pointer text-slate-200">
          <input type="checkbox" checked={showShelters} onChange={(e) => setShowShelters(e.target.checked)} className="accent-emerald-400" />
          Zones &amp; Shelters
        </label>
        <label className="flex items-center gap-2 cursor-pointer text-slate-200">
          <input
            type="checkbox"
            checked={showRejectedRoutes}
            onChange={(e) => setShowRejectedRoutes(e.target.checked)}
            className="accent-slate-400"
          />
          Rejected Routes (Dashed)
        </label>
      </fieldset>

      {/* Legend */}
      <div className="absolute bottom-3 left-3 z-[400] bg-slate-950/90 backdrop-blur border border-slate-800 rounded-lg px-3 py-2 text-[10px] text-slate-300 flex flex-wrap gap-3 shadow-xl">
        <span className="flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-blue-500 inline-block" /> Depot
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-cyan-400 inline-block" /> En-Route Vehicle
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 inline-block" /> Idle Vehicle / Safe Route
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-amber-400 inline-block" /> Flood Zone / Caution
        </span>
        <span className="flex items-center gap-1">
          <span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" /> Closure / Blocked
        </span>
      </div>

      <MapContainer center={CITY_VIEWS.bengaluru.center} zoom={11} className="w-full h-full">
        <MapFlyController view={cityView} />
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {/* Zone Flood Polygons & Shelters */}
        {showFloods &&
          state.hazards
            .filter((h) => h.hazard_type === 'FLOOD')
            .map((h) => (
              <Polygon
                key={h.id}
                positions={h.geometry}
                pathOptions={{ color: '#f59e0b', fillColor: '#f59e0b', fillOpacity: 0.22, weight: 1.5 }}
              >
                <Popup>
                  <div className="text-slate-900 text-xs space-y-1">
                    <div className="font-bold">{h.name}</div>
                    <div>{h.description}</div>
                  </div>
                </Popup>
              </Polygon>
            ))}

        {/* Road Closures */}
        {showClosures &&
          state.hazards
            .filter((h) => h.hazard_type === 'CLOSURE')
            .map((h) => (
              <Polyline
                key={h.id}
                positions={h.geometry}
                pathOptions={{ color: '#ef4444', weight: 6, opacity: 0.9 }}
              >
                <Tooltip sticky>
                  <span>CLOSURE: {h.name}</span>
                </Tooltip>
              </Polyline>
            ))}

        {showClosures &&
          state.hazards
            .filter((h) => h.hazard_type === 'CLOSURE' && h.lat && h.lon)
            .map((h) => (
              <CircleMarker
                key={`${h.id}-dot`}
                center={[h.lat!, h.lon!]}
                radius={8}
                pathOptions={{ color: '#ef4444', fillColor: '#dc2626', fillOpacity: 0.85, weight: 2 }}
              >
                <Popup>
                  <div className="text-slate-900 text-xs">
                    <strong>{h.name}</strong>
                    <div>{h.description}</div>
                  </div>
                </Popup>
              </CircleMarker>
            ))}

        {/* Zones & Shelters */}
        {showShelters &&
          state.zones.map((z) => (
            <CircleMarker
              key={z.id}
              center={[z.center_lat, z.center_lon]}
              radius={10}
              pathOptions={{ color: '#a855f7', fillColor: '#a855f7', fillOpacity: 0.25, weight: 2 }}
            >
              <Tooltip direction="top">
                Zone {z.code}: {z.name}
              </Tooltip>
              <Popup>
                <div className="text-slate-900 text-xs space-y-1">
                  <div className="font-bold">
                    Zone {z.code}: {z.name}
                  </div>
                  <div>Population: {z.population.toLocaleString()}</div>
                  <div>Shelters: {z.shelters.map((s) => s.name).join(', ')}</div>
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {/* Rejected / Unselected Routes (Dashed Grey) */}
        {showRejectedRoutes &&
          rejectedRoutes.map((r) => {
            const isFadingOld = recentRerouteRouteIds?.oldId === r.id;
            return (
              <Polyline
                key={r.id}
                positions={r.geometry}
                pathOptions={{
                  color: isFadingOld ? '#ef4444' : '#94a3b8',
                  weight: isFadingOld ? 4 : 2.5,
                  opacity: isFadingOld ? 0.55 : 0.45,
                  dashArray: '6, 8',
                }}
              >
                <Tooltip sticky>
                  <span>
                    REJECTED/ALT ({r.safety_level} {r.safety_score}/100): {r.reasoning}
                  </span>
                </Tooltip>
              </Polyline>
            );
          })}

        {/* Selected Active Routes */}
        {selectedRoutes.map((r) => {
          const isNewReroute = recentRerouteRouteIds?.newId === r.id;
          return (
            <Polyline
              key={r.id}
              positions={r.geometry}
              pathOptions={{
                color: isNewReroute ? '#22d3ee' : routeColor(r.safety_level),
                weight: isNewReroute ? 6 : 4.5,
                opacity: 0.92,
              }}
            >
              <Tooltip sticky>
                <span>
                  {r.origin_warehouse_id} → Zone {r.destination_zone} | {r.safety_level} ({r.safety_score}/100) | {r.distance_km} km · {r.eta_minutes} min
                </span>
              </Tooltip>
            </Polyline>
          );
        })}

        {/* Warehouses / Depots */}
        {state.warehouses.map((wh) => (
          <CircleMarker
            key={wh.id}
            center={[wh.lat, wh.lon]}
            radius={9}
            pathOptions={{ color: '#93c5fd', fillColor: '#2563eb', fillOpacity: 0.95, weight: 2 }}
          >
            <Tooltip direction="top">
              {wh.id}: {wh.name}
            </Tooltip>
            <Popup>
              <div className="text-slate-900 text-xs space-y-1">
                <div className="font-bold">
                  {wh.name} ({wh.id})
                </div>
                <div>Total Available: {wh.total_available.toLocaleString()} units</div>
              </div>
            </Popup>
          </CircleMarker>
        ))}

        {/* Vehicles */}
        {state.vehicles.map((v) => (
          <CircleMarker
            key={v.id}
            center={[v.current_lat, v.current_lon]}
            radius={v.status === 'EN_ROUTE' ? 8 : 6}
            pathOptions={{
              color: '#0f172a',
              fillColor: vehicleColor(v.status),
              fillOpacity: 1,
              weight: 2,
            }}
          >
            <Tooltip direction="right">
              {v.name} ({v.status})
            </Tooltip>
            <Popup>
              <div className="text-slate-900 text-xs space-y-1">
                <div className="font-bold">
                  {v.name} ({v.callsign})
                </div>
                <div>Type: {v.vehicle_type}</div>
                <div>Status: {v.status}</div>
                <div>Capacity: {v.capacity_units} units</div>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </section>
  );
}
