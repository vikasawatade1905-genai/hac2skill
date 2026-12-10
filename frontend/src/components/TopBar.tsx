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
    <header className="min-h-14 border-b border-slate-800/90 bg-[#0b1120] px-4 py-2 flex flex-wrap items-center justify-between gap-2.5 shrink-0">
      <div className="flex flex-wrap items-center gap-2.5 min-w-0">
        <div className="h-8 w-8 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400 shrink-0">
          <ShieldAlert className="w-4 h-4" />
        </div>
        <div className="truncate">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-sm tracking-wide text-slate-100">AEGIS SWARM</span>
            <span className="hidden xl:inline text-[11px] text-slate-400">
              Bengaluru Emergency Logistics Command
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-1.5 ml-1">
          <span
            className={`px-2 py-0.5 rounded text-[11px] font-mono border flex items-center gap-1 ${
              config.ai_mode === 'AI'
                ? 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40'
                : 'bg-amber-500/15 text-amber-300 border-amber-500/40'
            }`}
            title="AI Mode uses Gemini proposals; Fallback Mode uses 100% deterministic Python swarm logic."
          >
            <Bot className="w-3 h-3" />
            {config.ai_mode} MODE
          </span>
          <span
            className="px-2 py-0.5 rounded text-[11px] font-mono bg-slate-800 text-slate-300 border border-slate-700 flex items-center gap-1"
            title="Open-Meteo weather can run live; Bengaluru depots, fleet GPS, flood zones & road closures are simulated demo data."
          >
            <Database className="w-3 h-3 text-cyan-400" />
            DEMO DATA
          </span>
          <span
            className={`px-2 py-0.5 rounded text-[11px] font-mono border flex items-center gap-1 ${
              wsStatus === 'CONNECTED'
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
                : wsStatus === 'POLLING'
                ? 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40'
                : wsStatus === 'CONNECTING'
                ? 'bg-amber-500/15 text-amber-300 border-amber-500/40'
                : 'bg-red-500/15 text-red-300 border-red-500/40'
            }`}
          >
            {wsStatus === 'CONNECTED' || wsStatus === 'POLLING' ? (
              <Wifi className="w-3 h-3" />
            ) : (
              <WifiOff className="w-3 h-3" />
            )}
            {wsStatus === 'POLLING' ? 'LIVE SYNC' : `WS: ${wsStatus}`}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <button
          onClick={onToggleAutoDispatch}
          disabled={busy}
          className={`px-2.5 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer flex items-center gap-1.5 ${
            config.auto_dispatch
              ? 'bg-emerald-500/10 text-emerald-300 border-emerald-500/40 hover:bg-emerald-500/20'
              : 'bg-amber-500/15 text-amber-300 border-amber-500/40 hover:bg-amber-500/25'
          }`}
          title="Toggle autonomous dispatch vs human-in-the-loop approval"
        >
          <Activity className="w-3.5 h-3.5" />
          <span className="hidden lg:inline">{config.auto_dispatch ? 'Auto-Dispatch' : 'Approval Mode'}</span>
        </button>

        <button
          onClick={onToggleJudgeMode}
          className={`px-2.5 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer flex items-center gap-1.5 ${
            judgeMode
              ? 'bg-cyan-500/20 text-cyan-200 border-cyan-400/50'
              : 'bg-slate-800/80 text-slate-300 border-slate-700 hover:bg-slate-800'
          }`}
          title="Toggle Judge Mode live phase narration stepper"
        >
          <Eye className="w-3.5 h-3.5" />
          <span className="hidden lg:inline">Judge Mode</span>
        </button>

        {!isRunning && !isPaused ? (
          <button
            onClick={onSimStart}
            disabled={busy}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-500 hover:bg-cyan-400 text-slate-950 transition cursor-pointer flex items-center gap-1.5 shadow-lg shadow-cyan-500/20 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            RUN DISASTER SIMULATION
          </button>
        ) : (
          <div className="flex items-center gap-1.5">
            {isRunning ? (
              <button
                onClick={onSimPause}
                disabled={busy}
                className="px-2.5 py-1.5 rounded-lg text-xs font-medium bg-amber-500/20 text-amber-300 border border-amber-500/40 hover:bg-amber-500/30 cursor-pointer flex items-center gap-1"
              >
                <Pause className="w-3.5 h-3.5" />
                Pause
              </button>
            ) : (
              <button
                onClick={onSimResume}
                disabled={busy}
                className="px-2.5 py-1.5 rounded-lg text-xs font-medium bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/30 cursor-pointer flex items-center gap-1"
              >
                <Play className="w-3.5 h-3.5" />
                Resume
              </button>
            )}
          </div>
        )}

        <button
          onClick={onSimReset}
          disabled={busy}
          className="px-2.5 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 cursor-pointer flex items-center gap-1 disabled:opacity-50"
          title="Reset database to clean Bengaluru seed state"
        >
          <RotateCcw className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">Reset</span>
        </button>
      </div>
    </header>
  );
}
