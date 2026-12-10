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
        <h2 className="text-base font-bold text-[#2B1D16]">System Settings &amp; Operational Mode</h2>
        <p className="text-xs text-[#5C473D]">
          Configure human-in-the-loop approval, simulation playback speed, and inspect live/fallback dependencies.
        </p>
      </div>

      <div className="rounded-xl border border-[#E8C9B5] bg-white p-5 space-y-5 text-xs shadow-xs">
        <div className="flex items-center justify-between gap-4">
          <div>
            <div className="font-bold text-sm text-[#2B1D16] flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
              Dispatch Autonomy Mode
            </div>
            <p className="text-[#5C473D] mt-0.5">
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
                ? 'bg-emerald-100 text-emerald-900 border-emerald-300'
                : 'bg-amber-100 text-amber-900 border-amber-300'
            }`}
          >
            {state.config.auto_dispatch ? 'AUTO_DISPATCH = ON' : 'HUMAN APPROVAL = ON'}
          </button>
        </div>

        <div className="pt-4 border-t border-[#F5E4D8] space-y-2">
          <div className="flex items-center justify-between">
            <span className="font-bold text-sm text-[#2B1D16] flex items-center gap-1.5">
              <Settings className="w-4 h-4 text-[#C2410C]" aria-hidden="true" />
              Simulation &amp; Fleet Speed Multiplier
            </span>
            <span className="font-mono font-semibold text-[#C2410C]">{state.config.sim_speed}x</span>
          </div>
          <div className="flex gap-2" role="group" aria-label="Simulation speed presets">
            {[0.5, 1.0, 2.0, 4.0].map((sp) => (
              <button
                key={sp}
                type="button"
                aria-pressed={Math.abs(state.config.sim_speed - sp) < 0.01}
                onClick={() => updateSpeed(sp)}
                disabled={saving}
                className={`px-3 py-1.5 rounded-lg font-mono font-semibold border cursor-pointer ${
                  Math.abs(state.config.sim_speed - sp) < 0.01
                    ? 'bg-[#FFE3D0] text-[#9A3412] border-[#EAA582]'
                    : 'bg-[#FFF8F2] text-[#5C473D] border-[#E8C9B5] hover:text-[#2B1D16]'
                }`}
              >
                {sp}x
              </button>
            ))}
          </div>
        </div>

        <div className="pt-4 border-t border-[#F5E4D8] flex items-center justify-between">
          <div>
            <div className="font-bold text-sm text-[#2B1D16]">Restore Clean Seed State</div>
            <p className="text-[#5C473D]">Wipes operational history and restores exact Bengaluru + Hyderabad demo seed.</p>
          </div>
          <button
            type="button"
            onClick={onReset}
            className="px-3.5 py-2 rounded-lg font-semibold bg-rose-100 hover:bg-rose-200/80 text-rose-900 border border-rose-300 cursor-pointer flex items-center gap-1.5"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            Reset Demo Data
          </button>
        </div>
      </div>

      {health && (
        <div className="rounded-xl border border-[#E8C9B5] bg-white p-4 space-y-2 shadow-xs">
          <div className="text-xs font-bold uppercase tracking-wider text-[#2B1D16]">
            Backend Health &amp; Dependency Status (`/api/health`)
          </div>
          <pre className="rounded-lg bg-[#FFF8F2] border border-[#E8C9B5] p-3 text-xs text-[#2B1D16] overflow-auto">
            {JSON.stringify(health, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
