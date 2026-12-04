import React from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  IndianRupee,
} from 'lucide-react';
import { formatINR } from '../utils/formatters';

export function KpiStrip({ runState, activeInventoryCount }) {
  const analyses = runState?.inventory_analyses || [];
  const criticalCount = analyses.filter((a) => a.risk_tier === 'CRITICAL').length;
  const highCount = analyses.filter((a) => a.risk_tier === 'HIGH').length;
  const flaggedCount = runState?.flagged_skus?.length || 0;

  const budget = runState?.budget_summary || {
    budget_limit_inr: 500000,
    hitl_threshold_inr: 100000,
    auto_approved_amount_inr: 0,
    hitl_approved_amount_inr: 0,
    pending_hitl_amount_inr: 0,
    committed_and_pending_inr: 0,
    deferred_amount_inr: 0,
    remaining_budget_inr: 500000,
    utilization_pct: 0,
    budget_compliant: true,
  };

  const pos = runState?.purchase_orders || [];
  const autoApprovedCount = pos.filter((p) => p.status === 'AUTO_APPROVED').length;
  const hitlApprovedCount = pos.filter((p) => p.status === 'APPROVED').length;
  const pendingHitlCount = pos.filter((p) => p.status === 'PENDING_HITL_APPROVAL').length;
  const deferredCount = pos.filter((p) => p.status === 'DEFERRED_BUDGET').length;

  const utilizationPct = Math.min(100, budget.utilization_pct || 0);

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
      {/* Card 1: Inventory Risk */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-400">Stockout Risk Audit</span>
          <AlertTriangle className="h-4 w-4 text-rose-400" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-2xl font-bold text-white">
            {runState ? `${flaggedCount} / ${analyses.length}` : `${activeInventoryCount} SKUs`}
          </span>
          <span className="text-xs text-slate-400">flagged for PO</span>
        </div>
        <div className="mt-2.5 flex items-center gap-2 text-xs">
          <span className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30 font-medium">
            {criticalCount} Critical
          </span>
          <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 border border-amber-500/30 font-medium">
            {highCount} High
          </span>
        </div>
      </div>

      {/* Card 2: Budget Guard */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-400">Cycle Budget Cap (₹5L)</span>
          <IndianRupee className="h-4 w-4 text-cyan-400" />
        </div>
        <div className="mt-2 flex items-baseline justify-between gap-2">
          <span className="text-2xl font-bold text-white">
            {formatINR(budget.committed_and_pending_inr)}
          </span>
          <span className="text-xs font-mono text-cyan-300">{budget.utilization_pct}%</span>
        </div>
        <div className="mt-2.5 h-2 w-full rounded-full bg-slate-800 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              utilizationPct > 95 ? 'bg-amber-400' : 'bg-cyan-500'
            }`}
            style={{ width: `${utilizationPct}%` }}
          />
        </div>
        <div className="mt-2 flex justify-between text-[11px] text-slate-400">
          <span>Remaining: {formatINR(budget.remaining_budget_inr)}</span>
          <span>Cap: {formatINR(budget.budget_limit_inr)}</span>
        </div>
      </div>

      {/* Card 3: Auto & Finalized POs */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-400">Authorized POs</span>
          <CheckCircle2 className="h-4 w-4 text-emerald-400" />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-2xl font-bold text-white">
            {autoApprovedCount + hitlApprovedCount}
          </span>
          <span className="text-xs text-slate-400">
            ({autoApprovedCount} auto &bull; {hitlApprovedCount} HITL)
          </span>
        </div>
        <div className="mt-2.5 text-xs text-emerald-300 font-medium">
          Value: {formatINR(budget.auto_approved_amount_inr + budget.hitl_approved_amount_inr)}
        </div>
      </div>

      {/* Card 4: HITL Queue & Deferred */}
      <div
        className={`rounded-xl border p-4 ${
          pendingHitlCount > 0
            ? 'border-amber-500/50 bg-amber-500/10'
            : 'border-slate-800 bg-slate-900/80'
        }`}
      >
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-slate-300">HITL Gate (&gt; ₹1,00,000)</span>
          <Clock
            className={`h-4 w-4 ${
              pendingHitlCount > 0 ? 'text-amber-300 animate-pulse' : 'text-slate-400'
            }`}
          />
        </div>
        <div className="mt-2 flex items-baseline gap-2">
          <span className="text-2xl font-bold text-white">{pendingHitlCount}</span>
          <span className="text-xs text-slate-300">awaiting approval</span>
        </div>
        <div className="mt-2.5 flex items-center justify-between text-xs">
          <span className="text-amber-200 font-medium">
            {formatINR(budget.pending_hitl_amount_inr)} held
          </span>
          <span className="text-slate-400">{deferredCount} deferred</span>
        </div>
      </div>
    </div>
  );
}
