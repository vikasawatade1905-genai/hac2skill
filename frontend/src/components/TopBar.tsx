import {
  Activity,
  Bot,
  Database,
  Eye,
  Pause,
  Play,
  RotateCcw,
  ShieldAlert,
  Wifi,
  WifiOff,
} from 'lucide-react';
import type { RuntimeConfig, SimulationState } from '../types';
import type { WsStatus } from '../hooks/useSwarmState';

interface TopBarProps {
  config: RuntimeConfig;
  simulation: SimulationState;
  wsStatus: WsStatus;
  judgeMode: boolean;
  onToggleJudgeMode: () => void;
  onToggleAutoDispatch: () => void;
  onSimStart: () => void;
  onSimPause: () => void;
  onSimResume: () => void;
  onSimReset: () => void;
  busy: boolean;
}

export function TopBar({
  config,
  simulation,
  wsStatus,
  judgeMode,
  onToggleJudgeMode,
  onToggleAutoDispatch,
  onSimStart,
  onSimPause,
  onSimResume,
  onSimReset,
  busy,
}: TopBarProps) {
  const isRunning = simulation.status === 'RUNNING';
  const isPaused = simulation.status === 'PAUSED';

  return (
    <header className="min-h-14 border-b border-[#F0CFC0] bg-[#FFF4EB] px-4 py-2 flex flex-wrap items-center justify-between gap-2.5 shrink-0 shadow-xs">
      <div className="flex flex-wrap items-center gap-2.5 min-w-0">
        <div
          className="h-8 w-8 rounded-lg bg-[#FFE3D0] border border-[#F0B494] flex items-center justify-center text-[#B93815] shrink-0"
          aria-hidden="true"
        >
          <ShieldAlert className="w-4 h-4" />
        </div>
        <div className="truncate">
          <div className="flex items-center gap-2">
            <h1 className="font-bold text-sm tracking-wide text-[#2B1D16]">AEGIS SWARM</h1>
            <span className="hidden xl:inline text-[11px] font-medium text-[#6B4E40]">
              Emergency Logistics Command
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 ml-1" role="status" aria-live="polite">
          <span
            className={`px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold border flex items-center gap-1 ${
              config.ai_mode === 'AI'
                ? 'bg-orange-100 text-orange-900 border-orange-300'
                : 'bg-amber-100 text-amber-900 border-amber-300'
            }`}
            title="AI Mode uses Gemini proposals; Fallback Mode uses 100% deterministic Python swarm logic."
          >
            <Bot className="w-3 h-3" aria-hidden="true" />
            {config.ai_mode} MODE
          </span>
          <span
            className="px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold bg-white text-[#4A352B] border border-[#E8C9B5] flex items-center gap-1"
            title="Open-Meteo weather can run live; depots, fleet GPS, flood zones & road closures are simulated demo data."
          >
            <Database className="w-3 h-3 text-[#C2410C]" aria-hidden="true" />
            DEMO DATA
          </span>
          <span
            className={`px-2 py-0.5 rounded-md text-[11px] font-mono font-semibold border flex items-center gap-1 ${
              wsStatus === 'CONNECTED'
                ? 'bg-emerald-100 text-emerald-900 border-emerald-300'
                : wsStatus === 'POLLING'
                ? 'bg-[#FFE8D6] text-[#9A3412] border-[#F4B896]'
                : wsStatus === 'CONNECTING'
                ? 'bg-amber-100 text-amber-900 border-amber-300'
                : 'bg-rose-100 text-rose-900 border-rose-300'
            }`}
          >
            {wsStatus === 'CONNECTED' || wsStatus === 'POLLING' ? (
              <Wifi className="w-3 h-3" aria-hidden="true" />
            ) : (
              <WifiOff className="w-3 h-3" aria-hidden="true" />
            )}
            {wsStatus === 'POLLING' ? 'LIVE SYNC' : `WS: ${wsStatus}`}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <button
          type="button"
          onClick={onToggleAutoDispatch}
          disabled={busy}
          aria-pressed={config.auto_dispatch}
          aria-label={
            config.auto_dispatch
              ? 'Auto-Dispatch enabled; click to switch to Human Approval Mode'
              : 'Human Approval Mode enabled; click to switch to Auto-Dispatch'
          }
          className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer flex items-center gap-1.5 ${
            config.auto_dispatch
              ? 'bg-emerald-100 text-emerald-900 border-emerald-300 hover:bg-emerald-200/70'
              : 'bg-amber-100 text-amber-900 border-amber-300 hover:bg-amber-200/70'
          }`}
          title="Toggle autonomous dispatch vs human-in-the-loop approval"
        >
          <Activity className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="hidden lg:inline">{config.auto_dispatch ? 'Auto-Dispatch' : 'Approval Mode'}</span>
        </button>

        <button
          type="button"
          onClick={onToggleJudgeMode}
          aria-pressed={judgeMode}
          aria-label="Toggle Judge Mode narration stepper"
          className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition cursor-pointer flex items-center gap-1.5 ${
            judgeMode
              ? 'bg-[#FFE3D0] text-[#9A3412] border-[#EAA582]'
              : 'bg-white text-[#4A352B] border-[#E8C9B5] hover:bg-[#FFF8F2]'
          }`}
          title="Toggle Judge Mode live phase narration stepper"
        >
          <Eye className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="hidden lg:inline">Judge Mode</span>
        </button>

        {!isRunning && !isPaused ? (
          <button
            type="button"
            onClick={onSimStart}
            disabled={busy}
            className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-[#C2410C] hover:bg-[#9A3412] text-white transition cursor-pointer flex items-center gap-1.5 shadow-sm disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" aria-hidden="true" />
            RUN DISASTER SIMULATION
          </button>
        ) : (
          <div className="flex items-center gap-1.5">
            {isRunning ? (
              <button
                type="button"
                onClick={onSimPause}
                disabled={busy}
                className="px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-amber-100 text-amber-900 border border-amber-300 hover:bg-amber-200/70 cursor-pointer flex items-center gap-1"
              >
                <Pause className="w-3.5 h-3.5" aria-hidden="true" />
                Pause
              </button>
            ) : (
              <button
                type="button"
                onClick={onSimResume}
                disabled={busy}
                className="px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-100 text-emerald-900 border border-emerald-300 hover:bg-emerald-200/70 cursor-pointer flex items-center gap-1"
              >
                <Play className="w-3.5 h-3.5" aria-hidden="true" />
                Resume
              </button>
            )}
          </div>
        )}

        <button
          type="button"
          onClick={onSimReset}
          disabled={busy}
          aria-label="Reset simulation to clean seed state"
          className="px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-white hover:bg-[#FFF8F2] text-[#4A352B] border border-[#E8C9B5] cursor-pointer flex items-center gap-1 disabled:opacity-50"
          title="Reset database to clean seed state"
        >
          <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
          <span className="hidden sm:inline">Reset</span>
        </button>
      </div>
    </header>
  );
}
