import React from 'react';
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ClipboardCheck,
  Handshake,
  PauseCircle,
} from 'lucide-react';

export function AgentPipelineBar({ runState, onSelectTab }) {
  const hasRun = Boolean(runState);
  const flaggedCount = runState?.flagged_skus?.length ?? 0;
  const totalSkus = runState?.inventory_analyses?.length ?? 0;
  const selectionsCount = runState?.supplier_selections?.length ?? 0;
  const poCount = runState?.purchase_orders?.length ?? 0;
  const pendingHitlCount =
    runState?.purchase_orders?.filter((p) => p.status === 'PENDING_HITL_APPROVAL').length ?? 0;
  const isCompleted = runState?.status === 'COMPLETED';
  const isWaitingHitl = runState?.status === 'AWAITING_HUMAN_APPROVAL';

  const agents = [
    {
      id: 'inventory',
      title: '1. Inventory & Demand Analyst',
      icon: BarChart3,
      tool: 'calculate_inventory_metrics_tool',
      status: hasRun ? 'done' : 'idle',
      metric: hasRun ? `${flaggedCount}/${totalSkus} SKUs Flagged` : 'Ready to audit SKUs',
      accent: 'text-cyan-400 border-cyan-500/30 bg-cyan-500/10',
    },
    {
      id: 'suppliers',
      title: '2. Supplier & Cost Negotiator',
      icon: Handshake,
      tool: 'query_supplier_catalog_tool',
      status: hasRun ? 'done' : 'idle',
      metric: hasRun ? `${selectionsCount} Optimal Vendors Selected` : 'Multi-vendor quote engine',
      accent: 'text-indigo-400 border-indigo-500/30 bg-indigo-500/10',
    },
    {
      id: 'overview',
      title: '3. Procurement & Compliance + HITL',
      icon: ClipboardCheck,
      tool: 'check_budget_constraint_tool',
      status: isWaitingHitl ? 'hitl' : isCompleted ? 'done' : 'idle',
      metric: hasRun
        ? isWaitingHitl
          ? `${pendingHitlCount} POs Awaiting HITL (>₹1L)`
          : `${poCount} POs Finalized`
        : '₹5,00,000 Cap & >₹1,00,000 Gate',
      accent: isWaitingHitl
        ? 'text-amber-300 border-amber-500/40 bg-amber-500/10'
        : 'text-emerald-400 border-emerald-500/30 bg-emerald-500/10',
    },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 items-stretch">
      {agents.map((agent, index) => {
        const Icon = agent.icon;
        return (
          <div key={agent.id} className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onSelectTab(agent.id)}
              className={`w-full text-left rounded-xl border p-3.5 transition hover:brightness-110 ${
                hasRun ? agent.accent : 'bg-slate-900/70 border-slate-800 text-slate-300'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="text-xs font-semibold uppercase tracking-wide">
                    {agent.title}
                  </span>
                </div>
                {agent.status === 'done' && (
                  <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
                )}
                {agent.status === 'hitl' && (
                  <PauseCircle className="h-4 w-4 text-amber-300 shrink-0 animate-pulse" />
                )}
              </div>
              <div className="mt-2 text-sm font-semibold text-white">{agent.metric}</div>
              <div className="mt-1 text-[11px] font-mono text-slate-400 truncate">
                tool: {agent.tool}
              </div>
            </button>
            {index < agents.length - 1 && (
              <ArrowRight className="hidden md:block h-4 w-4 text-slate-600 shrink-0" />
            )}
          </div>
        );
      })}
    </div>
  );
}
