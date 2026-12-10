import { Suspense, lazy, useState } from 'react';
import { AlertTriangle, X } from 'lucide-react';
import { DecisionDrawer } from './components/DecisionDrawer';
import { JudgeOverlay } from './components/JudgeOverlay';
import { Sidebar, type PageId } from './components/Sidebar';
import { TopBar } from './components/TopBar';
import { useSwarmState } from './hooks/useSwarmState';
import { CommandCentrePage } from './pages/CommandCentrePage';
import { api } from './services/api';

const LiveMapPage = lazy(() => import('./pages/LiveMapPage').then((m) => ({ default: m.LiveMapPage })));
const AgentSwarmPage = lazy(() => import('./pages/AgentSwarmPage').then((m) => ({ default: m.AgentSwarmPage })));
const RequestsPage = lazy(() => import('./pages/RequestsPage').then((m) => ({ default: m.RequestsPage })));
const InventoryPage = lazy(() => import('./pages/InventoryPage').then((m) => ({ default: m.InventoryPage })));
const FleetPage = lazy(() => import('./pages/FleetPage').then((m) => ({ default: m.FleetPage })));
const DeliveriesPage = lazy(() => import('./pages/DeliveriesPage').then((m) => ({ default: m.DeliveriesPage })));
const AlertsPage = lazy(() => import('./pages/AlertsPage').then((m) => ({ default: m.AlertsPage })));
const SettingsPage = lazy(() => import('./pages/SettingsPage').then((m) => ({ default: m.SettingsPage })));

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
      <div className="min-h-screen bg-[#FFFBF7] text-[#2B1D16] flex items-center justify-center p-6" role="status" aria-live="polite">
        <div className="rounded-xl border border-[#E8C9B5] bg-white p-6 max-w-md w-full space-y-2 text-center shadow-md">
          <div className="text-sm font-semibold text-[#C2410C]">Connecting to AEGIS Swarm Command Centre...</div>
          {error && <div role="alert" className="text-xs text-rose-800">Error: {error}</div>}
        </div>
      </div>
    );
  }

  const pendingRequests = state.requests.filter((r) => r.status === 'PENDING_APPROVAL').length;

  return (
    <div className="min-h-screen bg-[#FFFBF7] text-[#2B1D16] flex flex-col">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:z-[2000] focus:top-2 focus:left-2 focus:px-3 focus:py-2 focus:rounded-lg focus:bg-[#C2410C] focus:text-white focus:font-semibold focus:text-xs"
      >
        Skip to main content
      </a>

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
        <div
          role="status"
          aria-live="assertive"
          className="fixed bottom-5 right-5 z-[1100] max-w-md rounded-xl border border-[#C2410C] bg-[#FFF8F2] px-4 py-3 shadow-2xl flex items-start gap-3"
        >
          <AlertTriangle className="w-5 h-5 text-[#C2410C] shrink-0 mt-0.5" aria-hidden="true" />
          <div className="text-xs space-y-1">
            <div className="font-bold text-[#9A3412]">AUTONOMOUS REROUTE EXECUTED</div>
            <div className="text-[#2B1D16]">{rerouteToast.message}</div>
          </div>
          <button
            type="button"
            onClick={dismissToast}
            aria-label="Dismiss reroute notification"
            className="text-[#5C473D] hover:text-[#2B1D16] cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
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

        <main id="main-content" tabIndex={-1} className="flex-1 p-4 lg:p-5 overflow-y-auto outline-none">
          <Suspense fallback={<div role="status" className="text-xs text-slate-300 p-4">Loading view...</div>}>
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
          </Suspense>
        </main>
      </div>

      <DecisionDrawer operationId={inspectOpId} onClose={() => setInspectOpId(null)} />
    </div>
  );
}

export default App;
