import type { DashboardState, OperationTrace, ParsedEmergencyResponse, RuntimeConfig, SimulationState } from '../types';

const isLocalHost =
  typeof window !== 'undefined' &&
  (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1');

export const API_BASE = import.meta.env.VITE_API_BASE_URL || (isLocalHost ? 'http://localhost:8000' : '');
export const WS_URL =
  import.meta.env.VITE_WS_URL || (isLocalHost ? 'ws://localhost:8000/ws/events' : '');

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<Record<string, unknown>>('/api/health'),
  getDashboard: () => request<DashboardState>('/api/dashboard'),
  parseRequest: (raw_text: string) =>
    request<ParsedEmergencyResponse>('/api/requests/parse', {
      method: 'POST',
      body: JSON.stringify({ raw_text }),
    }),
  createRequest: (body: {
    title: string;
    disaster_type: string;
    zone_code: string;
    affected_people: number;
    severity: string;
    items_requested?: Record<string, number>;
    vulnerable_groups?: string[];
    description?: string;
    auto_plan?: boolean;
  }) =>
    request<{ operation_id: string; request_id: string; orchestration: Record<string, unknown> | null }>('/api/requests', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  planRequest: (requestId: string) => request<Record<string, unknown>>(`/api/requests/${requestId}/plan`, { method: 'POST' }),
  dispatchRequest: (requestId: string) =>
    request<Record<string, unknown>>(`/api/requests/${requestId}/dispatch`, { method: 'POST' }),
  approveRequest: (requestId: string) =>
    request<Record<string, unknown>>(`/api/requests/${requestId}/approve`, { method: 'POST' }),
  rejectRequest: (requestId: string) =>
    request<Record<string, unknown>>(`/api/requests/${requestId}/reject`, { method: 'POST' }),
  getOperationTrace: (operationId: string) => request<OperationTrace>(`/api/operations/${operationId}/trace`),
  ackAlert: (alertId: string) => request<{ status: string }>(`/api/alerts/${alertId}/ack`, { method: 'POST' }),
  createHazard: (body: {
    name: string;
    hazard_type: 'FLOOD' | 'CLOSURE';
    severity: string;
    geometry: [number, number][];
    lat?: number;
    lon?: number;
    radius_km?: number;
    description?: string;
  }) =>
    request<{ id: string; reroutes_triggered: Array<Record<string, unknown>> }>('/api/hazards', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  triggerBreakdown: (vehicleId: string) =>
    request<{ vehicle_id: string; reassigned_to: string | null }>(`/api/vehicles/${vehicleId}/breakdown`, {
      method: 'POST',
    }),
  updateSettings: (body: { auto_dispatch?: boolean; sim_speed?: number }) =>
    request<RuntimeConfig>('/api/settings', { method: 'POST', body: JSON.stringify(body) }),
  simStart: () => request<SimulationState>('/api/demo/simulate', { method: 'POST' }),
  simPause: () => request<SimulationState>('/api/demo/pause', { method: 'POST' }),
  simResume: () => request<SimulationState>('/api/demo/resume', { method: 'POST' }),
  simReset: () => request<{ status: string; simulation: SimulationState; state: DashboardState }>('/api/demo/reset', { method: 'POST' }),
  runTriage: () =>
    request<{ ranked_outcomes: Array<Record<string, unknown>>; triage_explanation: string }>('/api/demo/triage', {
      method: 'POST',
    }),
};
