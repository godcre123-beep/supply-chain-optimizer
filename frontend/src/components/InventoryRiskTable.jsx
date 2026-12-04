import React, { useState } from 'react';
import { formatINR, RISK_STYLES } from '../utils/formatters';

export function InventoryRiskTable({ skus = [], analyses = [] }) {
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [riskFilter, setRiskFilter] = useState('ALL');

  const hasAnalyses = analyses && analyses.length > 0;
  const rows = hasAnalyses ? analyses : skus;
  const categories = ['ALL', ...Array.from(new Set(rows.map((r) => r.category)))];

  const filtered = rows.filter((row) => {
    if (categoryFilter !== 'ALL' && row.category !== categoryFilter) return false;
    if (hasAnalyses && riskFilter !== 'ALL' && row.risk_tier !== riskFilter) return false;
    return true;
  });

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/80 overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-800 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-white">
            Agent 1 &mdash; Warehouse SKU Inventory &amp; Stockout Risk Matrix
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Safety Stock = max(1.65 &times; &sigma; &times; &radic;L, 30% lead demand) &bull; ROP = (Daily Burn &times; Lead Time) + Safety Stock
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg text-xs bg-slate-950 border border-slate-700 text-slate-200 focus:outline-none focus:border-indigo-400"
          >
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat === 'ALL' ? 'All Categories' : cat}
              </option>
            ))}
          </select>

          {hasAnalyses && (
            <select
              value={riskFilter}
              onChange={(e) => setRiskFilter(e.target.value)}
              className="px-2.5 py-1.5 rounded-lg text-xs bg-slate-950 border border-slate-700 text-slate-200 focus:outline-none focus:border-indigo-400"
            >
              <option value="ALL">All Risk Tiers</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="HIGH">HIGH</option>
              <option value="MODERATE">MODERATE</option>
              <option value="HEALTHY">HEALTHY</option>
            </select>
          )}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-800 bg-slate-950/60 text-[11px] uppercase tracking-wider text-slate-400">
              <th className="py-3 px-4">SKU</th>
              <th className="py-3 px-4">Category</th>
              <th className="py-3 px-4 text-right">Stock</th>
              <th className="py-3 px-4 text-right">Daily Burn</th>
              <th className="py-3 px-4 text-right">Lead Time</th>
              <th className="py-3 px-4 text-right">Safety Stock</th>
              <th className="py-3 px-4 text-right">ROP</th>
              <th className="py-3 px-4 text-right">Cover (Days)</th>
              <th className="py-3 px-4">Risk Tier</th>
              <th className="py-3 px-4 text-right">Rec. Order</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70 text-xs">
            {filtered.map((item) => {
              const riskStyle = item.risk_tier ? RISK_STYLES[item.risk_tier] : null;
              const ropRatio = item.reorder_point
                ? Math.min(100, Math.round((item.current_stock / (item.reorder_point * 1.4)) * 100))
                : 50;

              return (
                <tr key={item.sku_id} className="hover:bg-slate-800/40 transition">
                  <td className="py-3 px-4">
                    <div className="font-medium text-white">{item.name}</div>
                    <div className="font-mono text-[11px] text-slate-400">{item.sku_id}</div>
                    {item.analyst_notes && (
                      <div className="text-[11px] text-slate-400 mt-1 max-w-md">
                        {item.analyst_notes}
                      </div>
                    )}
                  </td>
                  <td className="py-3 px-4 whitespace-nowrap text-slate-300">{item.category}</td>
                  <td className="py-3 px-4 text-right font-mono text-white whitespace-nowrap">
                    {item.current_stock} {item.unit}
                    {item.reorder_point && (
                      <div className="mt-1 h-1.5 w-20 ml-auto rounded-full bg-slate-800 overflow-hidden">
                        <div
                          className={`h-full rounded-full ${riskStyle?.bar || 'bg-slate-500'}`}
                          style={{ width: `${ropRatio}%` }}
                        />
                      </div>
                    )}
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-slate-300 whitespace-nowrap">
                    {item.daily_consumption}/d
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-slate-300 whitespace-nowrap">
                    {item.lead_time_days}d
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-slate-300 whitespace-nowrap">
                    {item.safety_stock ?? '—'}
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-slate-200 whitespace-nowrap">
                    {item.reorder_point ?? '—'}
                  </td>
                  <td className="py-3 px-4 text-right font-mono whitespace-nowrap">
                    {item.days_of_supply != null ? (
                      <span
                        className={
                          item.days_of_supply <= item.lead_time_days
                            ? 'text-rose-300 font-bold'
                            : 'text-slate-200'
                        }
                      >
                        {item.days_of_supply}d
                      </span>
                    ) : (
                      '—'
                    )}
                  </td>
                  <td className="py-3 px-4 whitespace-nowrap">
                    {item.risk_tier ? (
                      <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${riskStyle.badge}`}>
                        <span className={`h-1.5 w-1.5 rounded-full ${riskStyle.dot}`} />
                        {item.risk_tier}
                      </span>
                    ) : (
                      <span className="text-slate-500">Pending Run</span>
                    )}
                  </td>
                  <td className="py-3 px-4 text-right font-mono font-semibold whitespace-nowrap">
                    {item.recommended_order_qty > 0 ? (
                      <span className="text-cyan-300">
                        {item.recommended_order_qty} {item.unit}
                      </span>
                    ) : item.unit_cost_estimate_inr ? (
                      <span className="text-slate-500">
                        Est. {formatINR(item.unit_cost_estimate_inr)}/u
                      </span>
                    ) : (
                      <span className="text-slate-500">—</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
