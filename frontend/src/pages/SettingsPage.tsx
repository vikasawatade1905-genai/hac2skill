import { useEffect, useState } from 'react';
import { RotateCcw, Settings, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { DashboardState } from '../types';

export function SettingsPage({
  state,
  onRefresh,
  onReset,
}: {
  state: DashboardState;
  onRefresh: () => void;
  onReset: () => void;
}) {
  const [health, setHealth] = useState<Record<string, unknown> | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getHealth().then(setHealth).catch(() => null);
  }, []);

  const updateSpeed = async (speed: number) => {
    setSaving(true);
    try {
      await api.updateSettings({ sim_speed: speed });
      onRefresh();
    } finally {
      setSaving(false);
    }
  };

  const toggleAuto = async () => {
    setSaving(true);
    try {
      await api.updateSettings({ auto_dispatch: !state.config.auto_dispatch });
      onRefresh();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4 max-w-3xl">
      <div>
        <h2 className="text-base font-semibold text-slate-100">System Settings &amp; Operational Mode</h2>
        <p className="text-xs text-slate-400">
          Configure human-in-the-loop approval, simulation playback speed, and inspect live/fallback dependencies.
        </p>
      </div>

      <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-5 space-y-5 text-xs">
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="font-semibold text-sm text-slate-100 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-cyan-400" />
              Dispatch Autonomy Mode
            </div>
            <p className="text-slate-400 mt-0.5">
              When Auto-Dispatch is ON, validated orders launch immediately. When OFF, orders pause at PENDING_APPROVAL.
            </p>
          </div>
          <button
            type="button"
            onClick={toggleAuto}
            disabled={saving}
            aria-pressed={state.config.auto_dispatch}
            className={`px-3.5 py-2 rounded-lg font-semibold border cursor-pointer ${
              state.config.auto_dispatch
                ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                : 'bg-amber-500/20 text-amber-300 border-amber-500/40'
            }`}
          >
            {state.config.auto_dispatch ? 'AUTO_DISPATCH = ON' : 'HUMAN APPROVAL = ON'}
          </button>
        </div>

        <div className="pt-4 border-t border-slate-800 space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-sm text-slate-100 flex items-center gap-1.5">
              <Settings className="w-4 h-4 text-cyan-400" aria-hidden="true" />
              Simulation &amp; Fleet Speed Multiplier
            </span>
            <span className="font-mono text-cyan-300">{state.config.sim_speed}x</span>
          </div>
          <div className="flex gap-2" role="group" aria-label="Simulation speed presets">
            {[0.5, 1.0, 2.0, 4.0].map((sp) => (
              <button
                key={sp}
                type="button"
                aria-pressed={Math.abs(state.config.sim_speed - sp) < 0.01}
                onClick={() => updateSpeed(sp)}
                disabled={saving}
                className={`px-3 py-1.5 rounded-lg font-mono border cursor-pointer ${
                  Math.abs(state.config.sim_speed - sp) < 0.01
                    ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/50'
                    : 'bg-slate-900 text-slate-300 border-slate-800 hover:text-slate-100'
                }`}
              >
                {sp}x
              </button>
            ))}
          </div>
        </div>

        <div className="pt-4 border-t border-slate-800 flex items-center justify-between">
          <div>
            <div className="font-semibold text-sm text-slate-100">Restore Clean Seed State</div>
            <p className="text-slate-300">Wipes operational history and restores exact Bengaluru + Hyderabad demo seed.</p>
          </div>
          <button
            type="button"
            onClick={onReset}
            className="px-3.5 py-2 rounded-lg font-semibold bg-red-500/20 hover:bg-red-500/30 text-red-200 border border-red-500/40 cursor-pointer flex items-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            Reset Demo Data
          </button>
        </div>
      </div>

      {health && (
        <div className="rounded-xl border border-slate-800 bg-[#0d1424] p-4 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Backend Health &amp; Dependency Status (`/api/health`)
          </div>
          <pre className="rounded-lg bg-slate-950 border border-slate-800 p-3 text-xs text-slate-300 overflow-auto">
            {JSON.stringify(health, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
