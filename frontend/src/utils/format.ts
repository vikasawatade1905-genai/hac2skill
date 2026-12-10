export function formatTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  } catch {
    return iso;
  }
}

export function categoryLabel(cat: string): string {
  const labels: Record<string, string> = {
    drinking_water: 'Drinking Water',
    food_packets: 'Food Packets',
    medical_kits: 'Medical Kits',
    emergency_medicines: 'Emergency Meds',
    blankets: 'Blankets',
    fuel: 'Relief Fuel',
  };
  return labels[cat] || cat;
}

export function severityBadgeClass(sev: string): string {
  switch (sev) {
    case 'CRITICAL':
      return 'bg-red-500/20 text-red-300 border-red-500/40';
    case 'HIGH':
      return 'bg-amber-500/20 text-amber-300 border-amber-500/40';
    case 'MEDIUM':
      return 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40';
    default:
      return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40';
  }
}

export function statusBadgeClass(status: string): string {
  switch (status) {
    case 'COMPLETED':
    case 'IDLE':
    case 'GREEN':
      return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40';
    case 'EN_ROUTE':
    case 'IN_TRANSIT':
    case 'IN_PROGRESS':
    case 'RUNNING':
    case 'REROUTED':
      return 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40';
    case 'PENDING_APPROVAL':
    case 'WARNING':
    case 'PAUSED':
    case 'ASSIGNED':
    case 'AMBER':
      return 'bg-amber-500/15 text-amber-300 border-amber-500/40';
    case 'FAILED':
    case 'REJECTED':
    case 'UNAVAILABLE':
    case 'BLOCKED':
    case 'RED':
      return 'bg-red-500/15 text-red-300 border-red-500/40';
    default:
      return 'bg-slate-700/40 text-slate-300 border-slate-600';
  }
}
