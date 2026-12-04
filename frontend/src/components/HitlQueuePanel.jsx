import React, { useState } from 'react';
import {
  AlertOctagon,
  Check,
  RefreshCw,
  ShieldAlert,
  UserCheck,
  X,
} from 'lucide-react';
import { formatINR } from '../utils/formatters';

export function HitlQueuePanel({
  runState,
  onSubmitDecision,
  onReallocateDeferred,
  busyPoNumber,
}) {
  const [reviewerName, setReviewerName] = useState('VP Procurement');
  const [notesByPo, setNotesByPo] = useState({});

  if (!runState) return null;

  const pendingOrders = runState.purchase_orders.filter(
    (po) => po.status === 'PENDING_HITL_APPROVAL',
  );
  const deferredOrders = runState.purchase_orders.filter(
    (po) => po.status === 'DEFERRED_BUDGET',
  );
  const selectionsBySku = Object.fromEntries(
    (runState.supplier_selections || []).map((s) => [s.sku_id, s]),
  );

  const canReallocate =
    deferredOrders.length > 0 &&
    deferredOrders.some((po) => po.total_amount_inr <= runState.budget_summary.remaining_budget_inr);

  if (pendingOrders.length === 0 && !canReallocate) {
    return (
      <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-emerald-500/15 flex items-center justify-center text-emerald-300">
            <UserCheck className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-white">
              Human-in-the-Loop Gate Clear
            </h3>
            <p className="text-xs text-slate-400">
              All high-value Purchase Orders (&gt; ₹1,00,000) have been reviewed. Workflow status:{' '}
              <span className="font-mono text-emerald-300">{runState.status}</span>
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {pendingOrders.length > 0 && (
        <div className="rounded-xl border border-amber-500/40 bg-gradient-to-br from-amber-500/10 via-slate-900 to-slate-900 p-5 shadow-lg shadow-amber-950/20">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3 pb-4 border-b border-amber-500/20">
            <div className="flex items-start gap-3">
              <div className="h-10 w-10 rounded-xl bg-amber-500/20 border border-amber-400/40 flex items-center justify-center text-amber-300 shrink-0">
                <ShieldAlert className="h-5 w-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-bold text-white">
                    Human-in-the-Loop Approval Required
                  </h2>
                  <span className="px-2 py-0.5 rounded-full text-xs font-semibold bg-amber-500/20 text-amber-200 border border-amber-400/40">
                    {pendingOrders.length} High-Value PO{pendingOrders.length > 1 ? 's' : ''}
                  </span>
                </div>
                <p className="text-xs text-slate-300 mt-0.5">
                  Compliance Agent paused LangGraph execution at the HITL checkpoint because these POs exceed ₹1,00,000. Approve or reject to resume.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <label className="text-xs text-slate-400 whitespace-nowrap" htmlFor="reviewer-name">
                Approver:
              </label>
              <input
                id="reviewer-name"
                type="text"
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg text-xs bg-slate-950 border border-slate-700 text-white focus:outline-none focus:border-amber-400 w-44"
              />
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 lg:grid-cols-3 gap-4">
            {pendingOrders.map((po) => {
              const sel = selectionsBySku[po.sku_id];
              const isBusy = busyPoNumber === po.po_number;
              return (
                <div
                  key={po.po_number}
                  className="rounded-xl border border-slate-700/80 bg-slate-950/80 p-4 flex flex-col justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-amber-300">
                        {po.po_number}
                      </span>
                      <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-rose-500/15 text-rose-300 border border-rose-500/30">
                        {po.risk_tier}
                      </span>
                    </div>
                    <h4 className="mt-1.5 text-sm font-semibold text-white leading-snug">
                      {po.sku_name}
                    </h4>
                    <div className="text-xs text-slate-400 mt-0.5">
                      {po.sku_id} &bull; {po.vendor_name}
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-2 rounded-lg bg-slate-900/90 p-2.5 border border-slate-800 text-xs">
                      <div>
                        <span className="text-slate-400 block text-[11px]">PO Total</span>
                        <span className="text-base font-bold text-white">
                          {formatINR(po.total_amount_inr)}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-400 block text-[11px]">Qty &amp; Transit</span>
                        <span className="font-medium text-slate-200">
                          {po.quantity} {po.unit} &bull; {po.shipping_days}d
                        </span>
                      </div>
                    </div>

                    {sel && (
                      <p className="mt-2.5 text-[11px] text-slate-400 leading-relaxed">
                        {sel.negotiation_rationale}
                      </p>
                    )}
                  </div>

                  <div className="space-y-2 pt-2 border-t border-slate-800/80">
                    <input
                      type="text"
                      placeholder="Optional approval/rejection note..."
                      value={notesByPo[po.po_number] || ''}
                      onChange={(e) =>
                        setNotesByPo((prev) => ({ ...prev, [po.po_number]: e.target.value }))
                      }
                      className="w-full px-2.5 py-1.5 rounded-lg text-xs bg-slate-900 border border-slate-700 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-400"
                    />
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() =>
                          onSubmitDecision(po.po_number, {
                            decision: 'APPROVE',
                            reviewer_name: reviewerName || 'Procurement Lead',
                            notes: notesByPo[po.po_number] || '',
                          })
                        }
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 text-white transition disabled:opacity-50"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Approve PO
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() =>
                          onSubmitDecision(po.po_number, {
                            decision: 'REJECT',
                            reviewer_name: reviewerName || 'Procurement Lead',
                            notes: notesByPo[po.po_number] || '',
                          })
                        }
                        className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-rose-600/85 hover:bg-rose-500 text-white transition disabled:opacity-50"
                      >
                        <X className="h-3.5 w-3.5" />
                        Reject PO
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {canReallocate && (
        <div className="rounded-xl border border-cyan-500/40 bg-cyan-500/10 p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          <div className="flex items-start gap-3">
            <AlertOctagon className="h-5 w-5 text-cyan-300 mt-0.5 shrink-0" />
            <div>
              <h4 className="text-sm font-semibold text-white">
                Freed Budget Available for Deferred Orders
              </h4>
              <p className="text-xs text-slate-300 mt-0.5">
                {formatINR(runState.budget_summary.remaining_budget_inr)} is available under the ₹5,00,000 cap. Re-evaluate deferred SKUs to promote eligible orders.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onReallocateDeferred}
            disabled={busyPoNumber === 'REALLOCATE'}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 text-white shrink-0 transition disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${busyPoNumber === 'REALLOCATE' ? 'animate-spin' : ''}`} />
            Re-allocate Deferred Orders
          </button>
        </div>
      )}
    </div>
  );
}
