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
      return 'bg-rose-100 text-rose-900 border-rose-300';
    case 'HIGH':
      return 'bg-orange-100 text-orange-900 border-orange-300';
    case 'MEDIUM':
      return 'bg-amber-100 text-amber-900 border-amber-300';
    default:
      return 'bg-emerald-100 text-emerald-900 border-emerald-300';
  }
}

export function statusBadgeClass(status: string): string {
  switch (status) {
    case 'COMPLETED':
    case 'IDLE':
    case 'GREEN':
      return 'bg-emerald-100 text-emerald-900 border-emerald-300';
    case 'EN_ROUTE':
    case 'IN_TRANSIT':
    case 'IN_PROGRESS':
    case 'RUNNING':
    case 'REROUTED':
      return 'bg-orange-100 text-orange-900 border-orange-300';
    case 'PENDING_APPROVAL':
    case 'WARNING':
    case 'PAUSED':
    case 'ASSIGNED':
    case 'AMBER':
      return 'bg-amber-100 text-amber-900 border-amber-300';
    case 'FAILED':
    case 'REJECTED':
    case 'UNAVAILABLE':
    case 'BLOCKED':
    case 'RED':
      return 'bg-rose-100 text-rose-900 border-rose-300';
    default:
      return 'bg-[#FFF0E5] text-[#4A352B] border-[#E8C9B5]';
  }
}
