const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
});

const inrPreciseFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatINR(amount, precise = false) {
  const num = Number(amount || 0);
  return precise ? inrPreciseFormatter.format(num) : inrFormatter.format(num);
}

export function formatTimestamp(isoString) {
  if (!isoString) return '—';
  try {
    return new Date(isoString).toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  } catch {
    return isoString;
  }
}

export const RISK_STYLES = {
  CRITICAL: {
    badge: 'bg-rose-500/15 text-rose-300 border border-rose-500/40',
    dot: 'bg-rose-400',
    bar: 'bg-rose-500',
  },
  HIGH: {
    badge: 'bg-amber-500/15 text-amber-300 border border-amber-500/40',
    dot: 'bg-amber-400',
    bar: 'bg-amber-500',
  },
  MODERATE: {
    badge: 'bg-sky-500/15 text-sky-300 border border-sky-500/40',
    dot: 'bg-sky-400',
    bar: 'bg-sky-500',
  },
  HEALTHY: {
    badge: 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40',
    dot: 'bg-emerald-400',
    bar: 'bg-emerald-500',
  },
};

export const PO_STATUS_STYLES = {
  AUTO_APPROVED: {
    label: 'Auto-Approved',
    badge: 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/35',
  },
  APPROVED: {
    label: 'HITL Approved',
    badge: 'bg-teal-500/15 text-teal-300 border border-teal-500/35',
  },
  PENDING_HITL_APPROVAL: {
    label: 'Pending HITL Approval',
    badge: 'bg-amber-500/20 text-amber-200 border border-amber-400/50',
  },
  REJECTED: {
    label: 'Rejected',
    badge: 'bg-rose-500/15 text-rose-300 border border-rose-500/35',
  },
  DEFERRED_BUDGET: {
    label: 'Deferred (Budget Cap)',
    badge: 'bg-slate-700/60 text-slate-300 border border-slate-600',
  },
};
