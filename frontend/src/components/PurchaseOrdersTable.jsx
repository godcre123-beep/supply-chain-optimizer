import React, { useState } from 'react';
import { ChevronDown, ChevronUp, FileText } from 'lucide-react';
import { formatINR, PO_STATUS_STYLES, RISK_STYLES } from '../utils/formatters';

export function PurchaseOrdersTable({ purchaseOrders = [] }) {
  const [filter, setFilter] = useState('ALL');
  const [expandedPo, setExpandedPo] = useState(null);

  const filters = [
    { key: 'ALL', label: `All (${purchaseOrders.length})` },
    {
      key: 'PENDING_HITL_APPROVAL',
      label: `Pending HITL (${purchaseOrders.filter((p) => p.status === 'PENDING_HITL_APPROVAL').length})`,
    },
    {
      key: 'AUTHORIZED',
      label: `Authorized (${purchaseOrders.filter((p) => p.status === 'AUTO_APPROVED' || p.status === 'APPROVED').length})`,
    },
    {
      key: 'DEFERRED_BUDGET',
      label: `Deferred (${purchaseOrders.filter((p) => p.status === 'DEFERRED_BUDGET').length})`,
    },
  ];

  const visibleOrders = purchaseOrders.filter((po) => {
    if (filter === 'ALL') return true;
    if (filter === 'AUTHORIZED') {
      return po.status === 'AUTO_APPROVED' || po.status === 'APPROVED';
    }
    return po.status === filter;
  });

  const exportPoJson = (po) => {
    const blob = new Blob([JSON.stringify(po, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${po.po_number}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/80 overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-white">
            Generated Purchase Orders &amp; Compliance Ledger
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Orders prioritized by stockout urgency under ₹5,00,000 cycle cap; orders &gt; ₹1,00,000 gated for HITL.
          </p>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap">
          {filters.map((f) => (
            <button
              key={f.key}
              type="button"
              onClick={() => setFilter(f.key)}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium transition ${
                filter === f.key
                  ? 'bg-indigo-600 text-white'
                  : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-800 bg-slate-950/60 text-[11px] uppercase tracking-wider text-slate-400">
              <th className="py-3 px-4">PO #</th>
              <th className="py-3 px-4">SKU &amp; Component</th>
              <th className="py-3 px-4">Selected Vendor</th>
              <th className="py-3 px-4 text-right">Qty</th>
              <th className="py-3 px-4 text-right">Unit Rate</th>
              <th className="py-3 px-4 text-right">Total (INR)</th>
              <th className="py-3 px-4">Status</th>
              <th className="py-3 px-4 text-right">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70 text-xs">
            {visibleOrders.length === 0 ? (
              <tr>
                <td colSpan={8} className="py-8 text-center text-slate-400">
                  No purchase orders match this filter.
                </td>
              </tr>
            ) : (
              visibleOrders.map((po) => {
                const isExpanded = expandedPo === po.po_number;
                const statusStyle = PO_STATUS_STYLES[po.status] || PO_STATUS_STYLES.AUTO_APPROVED;
                const riskStyle = RISK_STYLES[po.risk_tier] || RISK_STYLES.HIGH;

                return (
                  <React.Fragment key={po.po_number}>
                    <tr className="hover:bg-slate-800/40 transition">
                      <td className="py-3 px-4 font-mono font-semibold text-indigo-300 whitespace-nowrap">
                        {po.po_number}
                      </td>
                      <td className="py-3 px-4">
                        <div className="font-medium text-white">{po.sku_name}</div>
                        <div className="flex items-center gap-2 mt-0.5 text-[11px] text-slate-400">
                          <span className="font-mono">{po.sku_id}</span>
                          <span className={`px-1.5 py-0.2 rounded text-[10px] font-semibold ${riskStyle.badge}`}>
                            {po.risk_tier}
                          </span>
                        </div>
                      </td>
                      <td className="py-3 px-4">
                        <div className="text-slate-200">{po.vendor_name}</div>
                        <div className="text-[11px] text-slate-400">
                          {po.shipping_days}d transit &bull; {po.payment_terms}
                        </div>
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-slate-200 whitespace-nowrap">
                        {po.quantity} {po.unit}
                      </td>
                      <td className="py-3 px-4 text-right font-mono text-slate-300 whitespace-nowrap">
                        {formatINR(po.unit_price_inr, true)}
                      </td>
                      <td className="py-3 px-4 text-right font-mono font-bold text-white whitespace-nowrap">
                        {formatINR(po.total_amount_inr)}
                      </td>
                      <td className="py-3 px-4 whitespace-nowrap">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${statusStyle.badge}`}>
                          {statusStyle.label}
                        </span>
                      </td>
                      <td className="py-3 px-4 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={() => setExpandedPo(isExpanded ? null : po.po_number)}
                          className="inline-flex items-center gap-1 px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
                        >
                          {isExpanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                        </button>
                      </td>
                    </tr>
                    {isExpanded && (
                      <tr className="bg-slate-950/80">
                        <td colSpan={8} className="px-5 py-3.5">
                          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
                            <div className="space-y-1 text-xs">
                              <div className="text-slate-300">
                                <span className="font-semibold text-slate-100">Compliance Audit:</span>{' '}
                                {po.compliance_reason}
                              </div>
                              {po.reviewed_by && (
                                <div className="text-slate-400">
                                  <span className="font-semibold text-slate-200">HITL Decision:</span>{' '}
                                  {po.status} by {po.reviewed_by} &mdash; &ldquo;{po.reviewer_notes}&rdquo;
                                </div>
                              )}
                            </div>
                            <button
                              type="button"
                              onClick={() => exportPoJson(po)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 shrink-0"
                            >
                              <FileText className="h-3.5 w-3.5" />
                              Export PO JSON
                            </button>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
