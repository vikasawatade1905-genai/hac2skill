import { useEffect, useState } from 'react';
import { Activity, ShieldAlert } from 'lucide-react';

interface HealthStatus {
  status: string;
  app_mode: string;
  ai_mode: string;
  auto_dispatch: boolean;
  sim_speed: number;
  dependencies: {
    gemini: string;
    open_meteo: string;
    osrm: string;
  };
  timestamp: string;
}

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data: HealthStatus) => setHealth(data))
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex items-center justify-center p-6">
      <div className="max-w-xl w-full rounded-xl border border-slate-800 bg-slate-900/90 p-6 shadow-2xl">
        <div className="flex items-center gap-3 mb-4">
          <div className="h-10 w-10 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight">AEGIS Swarm Command Centre</h1>
            <p className="text-xs text-slate-400">Autonomous Emergency Response &amp; Supply Chain Logistics</p>
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-300">
            Backend health check failed: {error}
          </div>
        )}

        {health && (
          <div className="space-y-3">
            <div className="flex items-center justify-between rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-3">
              <div className="flex items-center gap-2 text-emerald-300 text-sm font-medium">
                <Activity className="w-4 h-4" />
                Backend Connected ({health.status.toUpperCase()})
              </div>
              <div className="flex gap-2">
                <span className="px-2 py-0.5 rounded text-xs font-mono bg-amber-500/20 text-amber-300 border border-amber-500/40">
                  {health.ai_mode} MODE
                </span>
                <span className="px-2 py-0.5 rounded text-xs font-mono bg-cyan-500/20 text-cyan-300 border border-cyan-500/40">
                  DEMO DATA
                </span>
              </div>
            </div>
            <pre className="rounded-lg bg-slate-950 border border-slate-800 p-3 text-xs text-slate-300 overflow-auto">
              {JSON.stringify(health, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;
