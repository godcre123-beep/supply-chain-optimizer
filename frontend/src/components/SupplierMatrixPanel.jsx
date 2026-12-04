import React from 'react';
import { Award, CheckCircle2, Clock, Shield } from 'lucide-react';
import { formatINR, RISK_STYLES } from '../utils/formatters';

export function SupplierMatrixPanel({ selections = [] }) {
  if (!selections.length) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/80 p-8 text-center text-sm text-slate-400">
        Run the 3-Agent Optimizer to compare multi-vendor quotes, MOQs, bulk discounts, and cost-vs-urgency scores.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {selections.map((sel) => {
        const riskStyle = RISK_STYLES[sel.risk_tier] || RISK_STYLES.HIGH;
        return (
          <div
            key={sel.sku_id}
            className="rounded-xl border border-slate-800 bg-slate-900/80 p-5 space-y-4"
          >
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-2 pb-3 border-b border-slate-800">
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-mono text-xs text-indigo-300">{sel.sku_id}</span>
                  <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${riskStyle.badge}`}>
                    {sel.risk_tier}
                  </span>
                  <h4 className="text-sm font-semibold text-white">{sel.sku_name}</h4>
                </div>
                <p className="text-xs text-slate-400 mt-1">{sel.negotiation_rationale}</p>
              </div>
              <div className="text-left md:text-right shrink-0">
                <span className="text-[11px] text-slate-400 block">Selected Line Total</span>
                <span className="text-lg font-bold font-mono text-emerald-300">
                  {formatINR(sel.total_line_cost_inr)}
                </span>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {sel.evaluated_quotes.map((quote) => {
                const isWinner = quote.vendor_id === sel.selected_vendor_id;
                return (
                  <div
                    key={`${sel.sku_id}-${quote.vendor_id}`}
                    className={`rounded-xl border p-3.5 transition ${
                      isWinner
                        ? 'border-emerald-500/50 bg-emerald-500/10'
                        : 'border-slate-800 bg-slate-950/70'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-xs font-semibold text-white flex items-center gap-1.5">
                          {isWinner && <Award className="h-3.5 w-3.5 text-emerald-400 shrink-0" />}
                          {quote.vendor_name}
                        </div>
                        <div className="text-[11px] text-slate-400">{quote.location}</div>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold ${
                          isWinner
                            ? 'bg-emerald-500/20 text-emerald-200 border border-emerald-500/40'
                            : 'bg-slate-800 text-slate-300'
                        }`}
                      >
                        {quote.composite_score}/100
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-y-1.5 text-xs">
                      <span className="text-slate-400">Eff. Unit Rate</span>
                      <span className="text-right font-mono text-white">
                        {formatINR(quote.effective_unit_price_inr, true)}
                        {quote.discount_applied_pct > 0 && (
                          <span className="ml-1 text-[10px] text-emerald-300">
                            (-{quote.discount_applied_pct}%)
                          </span>
                        )}
                      </span>

                      <span className="text-slate-400">Order Qty (MOQ {quote.moq})</span>
                      <span className="text-right font-mono text-slate-200">{quote.order_qty}</span>

                      <span className="text-slate-400 flex items-center gap-1">
                        <Clock className="h-3 w-3" /> Transit
                      </span>
                      <span
                        className={`text-right font-mono ${
                          quote.meets_lead_time ? 'text-emerald-300' : 'text-rose-300'
                        }`}
                      >
                        {quote.shipping_days} days
                      </span>

                      <span className="text-slate-400 flex items-center gap-1">
                        <Shield className="h-3 w-3" /> Reliability
                      </span>
                      <span className="text-right font-mono text-slate-200">
                        {quote.reliability_score}%
                      </span>

                      <span className="text-slate-400 font-medium pt-1 border-t border-slate-800">
                        Total Quote
                      </span>
                      <span className="text-right font-mono font-bold text-white pt-1 border-t border-slate-800">
                        {formatINR(quote.total_cost_inr)}
                      </span>
                    </div>

                    {isWinner && (
                      <div className="mt-2.5 flex items-center gap-1 text-[11px] text-emerald-300 font-medium">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Selected Optimal Vendor ({quote.payment_terms})
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
