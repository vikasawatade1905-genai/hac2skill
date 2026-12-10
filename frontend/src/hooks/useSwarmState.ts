import { useCallback, useEffect, useRef, useState } from 'react';
import { api, WS_URL } from '../services/api';
import type { DashboardState, EventLog, SimulationState } from '../types';

export type WsStatus = 'CONNECTED' | 'CONNECTING' | 'POLLING' | 'DISCONNECTED';

export interface RerouteToast {
  id: string;
  message: string;
  oldRouteId?: string;
  newRouteId?: string;
}

export function useSwarmState() {
  const [state, setState] = useState<DashboardState | null>(null);
  const [wsStatus, setWsStatus] = useState<WsStatus>(WS_URL ? 'CONNECTING' : 'POLLING');
  const [error, setError] = useState<string | null>(null);
  const [rerouteToast, setRerouteToast] = useState<RerouteToast | null>(null);
  const [recentRerouteRouteIds, setRecentRerouteRouteIds] = useState<{ oldId?: string; newId?: string } | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const retryRef = useRef(0);
  const timerRef = useRef<number | null>(null);
  const unmountedRef = useRef(false);
  const seenRerouteIdsRef = useRef<Set<string>>(new Set());

  const triggerRerouteNotification = useCallback((ev: EventLog) => {
    if (seenRerouteIdsRef.current.has(ev.event_id)) return;
    seenRerouteIdsRef.current.add(ev.event_id);
    const oldId = ev.payload.old_route_id as string | undefined;
    const newId = ev.payload.new_route_id as string | undefined;
    setRecentRerouteRouteIds({ oldId, newId });
    setRerouteToast({
      id: ev.event_id,
      message: ev.reasoning || 'Autonomous reroute completed!',
      oldRouteId: oldId,
      newRouteId: newId,
    });
    setTimeout(() => setRerouteToast(null), 6500);
    setTimeout(() => setRecentRerouteRouteIds(null), 7000);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const data = await api.getDashboard();
      setState(data);
      setError(null);
      const rerouteEv = data.events.find((e) => e.event_type === 'REROUTE_COMPLETED');
      if (rerouteEv && (data.simulation.status === 'RUNNING' || data.simulation.current_phase === 'REPLAN')) {
        triggerRerouteNotification(rerouteEv);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard state');
    }
  }, [triggerRerouteNotification]);

  useEffect(() => {
    unmountedRef.current = false;
    refresh();

    // In serverless deployments (no WS_URL), poll REST cleanly every 1.8s
    if (!WS_URL) {
      setWsStatus('POLLING');
      const pollId = window.setInterval(() => {
        if (!unmountedRef.current) refresh();
      }, 1800);
      return () => {
        unmountedRef.current = true;
        clearInterval(pollId);
      };
    }

    const connect = () => {
      if (unmountedRef.current) return;
      setWsStatus('CONNECTING');
      const ws = new WebSocket(WS_URL);
      wsRef.current = ws;

      ws.onopen = () => {
        if (unmountedRef.current) return;
        retryRef.current = 0;
        setWsStatus('CONNECTED');
      };

      ws.onmessage = (evt) => {
        if (unmountedRef.current) return;
        try {
          const msg = JSON.parse(evt.data);
          if (msg.type === 'STATE_SNAPSHOT' && msg.data) {
            setState(msg.data as DashboardState);
            setError(null);
          } else if (msg.type === 'SIM_STATUS' && msg.data) {
            const sim = msg.data as SimulationState;
            setState((prev) => (prev ? { ...prev, simulation: sim } : prev));
          } else if (msg.type === 'EVENT' && msg.data) {
            const ev = msg.data as EventLog;
            setState((prev) => {
              if (!prev) return prev;
              const nextEvents = [ev, ...prev.events.filter((e) => e.event_id !== ev.event_id)].slice(0, 120);

              let nextVehicles = prev.vehicles;
              let nextDeliveries = prev.deliveries;
              if (ev.event_type === 'VEHICLE_MOVED') {
                const vid = ev.payload.vehicle_id as string;
                const lat = Number(ev.payload.lat);
                const lon = Number(ev.payload.lon);
                const legId = ev.payload.leg_id as string;
                const pct = Number(ev.payload.progress_pct ?? 0);
                const eta = Number(ev.payload.eta_minutes ?? 0);

                nextVehicles = prev.vehicles.map((v) =>
                  v.id === vid ? { ...v, current_lat: lat, current_lon: lon } : v
                );
                nextDeliveries = prev.deliveries.map((d) => ({
                  ...d,
                  legs: d.legs.map((l) =>
                    l.id === legId
                      ? { ...l, current_lat: lat, current_lon: lon, progress_pct: pct, eta_minutes: eta }
                      : l
                  ),
                }));
              }

              return {
                ...prev,
                events: nextEvents,
                vehicles: nextVehicles,
                deliveries: nextDeliveries,
              };
            });

            if (ev.event_type === 'REROUTE_COMPLETED') {
              triggerRerouteNotification(ev);
              refresh();
            } else if (
              ev.event_type === 'DELIVERY_COMPLETED' ||
              ev.event_type === 'DELIVERY_DISPATCHED' ||
              ev.event_type === 'VEHICLE_FAILURE' ||
              ev.event_type === 'ALERT_CREATED'
            ) {
              refresh();
            }
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (unmountedRef.current) return;
        setWsStatus('DISCONNECTED');
        const delayMs = Math.min(8000, 1000 * 2 ** retryRef.current);
        retryRef.current += 1;
        timerRef.current = window.setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      unmountedRef.current = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [refresh, triggerRerouteNotification]);

  return {
    state,
    wsStatus,
    error,
    rerouteToast,
    recentRerouteRouteIds,
    dismissToast: () => setRerouteToast(null),
    refresh,
  };
}
