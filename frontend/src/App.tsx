import { useState } from 'react';
import { AlertTriangle, X } from 'lucide-react';
import { DecisionDrawer } from './components/DecisionDrawer';
import { JudgeOverlay } from './components/JudgeOverlay';
import { Sidebar, type PageId } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useSwarmState } from './hooks/useSwarmState';
import { AgentSwarmPage } from './pages/AgentSwarmPage';
import { AlertsPage } from './pages/AlertsPage';
import { CommandCentrePage } from './pages/CommandCentrePage';
import { DeliveriesPage } from './pages/DeliveriesPage';
import { FleetPage } from './pages/FleetPage';
import { InventoryPage } from './pages/InventoryPage';
import { LiveMapPage } from './pages/LiveMapPage';
import { RequestsPage } from './pages/RequestsPage';
import { SettingsPage } from './pages/SettingsPage';
import { api } from './services/api';

export function App() {
  const { state, wsStatus, error, rerouteToast, recentRerouteRouteIds, dismissToast, refresh } = useSwarmState();
  const [activePage, setActivePage] = useState<PageId>('command');
  const [judgeMode, setJudgeMode] = useState(true);
  const [inspectOpId, setInspectOpId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleToggleAutoDispatch = async () => {
    if (!state) return;
    setBusy(true);
    try {
      await api.updateSettings({ auto_dispatch: !state.config.auto_dispatch });
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  const handleSimStart = async () => {
    setBusy(true);
    setJudgeMode(true);
    try {
      await api.simStart();
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  const handleSimPause = async () => {
    setBusy(true);
    try {
      await api.simPause();
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  const handleSimResume = async () => {
    setBusy(true);
    try {
      await api.simResume();
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  const handleSimReset = async () => {
    setBusy(true);
    try {
      await api.simReset();
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  if (!state) {
    return (
      <div className="min-h-screen bg-[#070b14] text-slate-200 flex items-center justify-center p-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/90 p-6 max-w-md w-full space-y-2 text-center">
          <div className="text-sm font-semibold text-cyan-300">Connecting to AEGIS Swarm Command Centre...</div>
          {error && <div className="text-xs text-red-400">Error: {error}</div>}
        </div>
      </div>
    );
  }

  const pendingRequests = state.requests.filter((r) => r.status === 'PENDING_APPROVAL').length;

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100 flex flex-col">
      <TopBar
        config={state.config}
        simulation={state.simulation}
        wsStatus={wsStatus}
        judgeMode={judgeMode}
        onToggleJudgeMode={() => setJudgeMode((j) => !j)}
        onToggleAutoDispatch={handleToggleAutoDispatch}
        onSimStart={handleSimStart}
        onSimPause={handleSimPause}
        onSimResume={handleSimResume}
        onSimReset={handleSimReset}
        busy={busy}
      />

      {judgeMode && <JudgeOverlay simulation={state.simulation} />}

      {/* Reroute Flash Toast */}
      {rerouteToast && (
        <div className="fixed bottom-5 right-5 z-[1100] max-w-md rounded-xl border border-cyan-400/60 bg-slate-950/95 px-4 py-3 shadow-2xl flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-cyan-400 shrink-0 mt-0.5" />
          <div className="text-xs space-y-1">
            <div className="font-semibold text-cyan-300">AUTONOMOUS REROUTE EXECUTED</div>
            <div className="text-slate-200">{rerouteToast.message}</div>
          </div>
          <button onClick={dismissToast} className="text-slate-400 hover:text-slate-200 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      <div className="flex flex-1 min-h-0">
        <Sidebar
          activePage={activePage}
          onSelect={setActivePage}
          unackAlerts={state.kpis.unacknowledged_alerts}
          pendingRequests={pendingRequests}
        />

        <main className="flex-1 p-4 lg:p-5 overflow-y-auto">
          {activePage === 'command' && (
            <CommandCentrePage
              state={state}
              recentRerouteRouteIds={recentRerouteRouteIds}
              onInspectOperation={setInspectOpId}
            />
          )}
          {activePage === 'map' && (
            <LiveMapPage state={state} recentRerouteRouteIds={recentRerouteRouteIds} onRefresh={refresh} />
          )}
          {activePage === 'swarm' && (
            <AgentSwarmPage state={state} onInspectOperation={setInspectOpId} />
          )}
          {activePage === 'requests' && (
            <RequestsPage state={state} onRefresh={refresh} onInspectOperation={setInspectOpId} />
          )}
          {activePage === 'inventory' && <InventoryPage state={state} />}
          {activePage === 'fleet' && <FleetPage state={state} onRefresh={refresh} />}
          {activePage === 'deliveries' && (
            <DeliveriesPage state={state} onRefresh={refresh} onInspectOperation={setInspectOpId} />
          )}
          {activePage === 'alerts' && <AlertsPage state={state} onRefresh={refresh} />}
          {activePage === 'settings' && (
            <SettingsPage state={state} onRefresh={refresh} onReset={handleSimReset} />
          )}
        </main>
      </div>

      <DecisionDrawer operationId={inspectOpId} onClose={() => setInspectOpId(null)} />
    </div>
  );
}

export default App;
