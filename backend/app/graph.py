"""LangGraph 3-Agent Supply Chain & Procurement Optimization Workflow."""

from __future__ import annotations

import json
from typing import Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from .config import Settings, get_settings
from .llm_helper import get_chat_model, invoke_agent_summary
from .models import (
    AgentTraceEvent,
    InventoryAnalysis,
    ProcurementGraphState,
    PurchaseOrder,
    SKUItem,
    SupplierSelection,
)
from .tools import (
    calculate_inventory_metrics,
    calculate_inventory_metrics_tool,
    check_budget_constraint_tool,
    evaluate_hitl_policy_tool,
    evaluate_supplier_quotes,
    generate_and_check_purchase_orders,
    query_supplier_catalog_tool,
    recalculate_budget_summary,
    utc_now_iso,
)


def _trace_event(
    agent: str,
    step: str,
    summary: str,
    tool_used: str | None = None,
    details: dict | None = None,
) -> dict:
    return AgentTraceEvent(
        timestamp=utc_now_iso(),
        agent=agent,
        step=step,
        tool_used=tool_used,
        summary=summary,
        details=details or {},
    ).model_dump()


def _resolve_runtime(state: ProcurementGraphState) -> tuple[Settings, object | None, str]:
    settings = get_settings()
    mode = state.get("mode_used") or settings.resolve_llm_mode()
    llm = get_chat_model(settings, mode)
    effective_mode = mode if llm is not None else "mock"
    return settings, llm, effective_mode


def inventory_analyst_node(state: ProcurementGraphState) -> dict:
    """
    Agent 1: Inventory & Demand Analyst
    Calculates safety stock, reorder points, days of supply, and flags stockout risks.
    """
    _, llm, effective_mode = _resolve_runtime(state)
    skus = [SKUItem(**item) for item in state["skus"]]
    target_cover = int(state.get("target_cover_days", 15))

    analyses = calculate_inventory_metrics(skus, target_cover_days=target_cover)
    flagged = [a for a in analyses if a.flagged_for_reorder]
    critical_count = sum(1 for a in flagged if a.risk_tier == "CRITICAL")
    high_count = sum(1 for a in flagged if a.risk_tier == "HIGH")

    fallback_summary = (
        f"Analyzed {len(analyses)} industrial SKUs using 95% service-level safety stock (z=1.65) "
        f"and {target_cover}-day target replenishment cover. Flagged {len(flagged)} SKUs for procurement "
        f"({critical_count} CRITICAL below lead-time runway, {high_count} HIGH below ROP)."
    )

    summary_text, used_live = invoke_agent_summary(
        llm=llm,
        system_prompt=(
            "You are the Inventory & Demand Analyst Agent in an industrial manufacturing supply chain. "
            "Provide a concise 2-sentence operational risk assessment based on the computed SKU metrics."
        ),
        user_prompt=(
            f"Total SKUs: {len(analyses)}, Flagged: {len(flagged)} "
            f"(CRITICAL={critical_count}, HIGH={high_count}). "
            f"Critical items: {[a.sku_id + ' (' + str(a.days_of_supply) + 'd cover)' for a in flagged if a.risk_tier == 'CRITICAL']}."
        ),
        fallback_summary=fallback_summary,
        tools=[calculate_inventory_metrics_tool],
    )

    logs = list(state.get("agent_logs", []))
    logs.append(
        _trace_event(
            agent="Inventory & Demand Analyst",
            step="Stockout Risk & ROP Audit",
            tool_used="calculate_inventory_metrics_tool",
            summary=summary_text,
            details={
                "total_skus": len(analyses),
                "flagged_count": len(flagged),
                "critical_count": critical_count,
                "high_count": high_count,
                "llm_active": used_live,
                "mode": effective_mode,
            },
        )
    )

    return {
        "updated_at": utc_now_iso(),
        "mode_used": effective_mode,
        "inventory_analyses": [a.model_dump() for a in analyses],
        "flagged_skus": [a.model_dump() for a in flagged],
        "agent_logs": logs,
        "status": "RUNNING",
    }


def supplier_negotiator_node(state: ProcurementGraphState) -> dict:
    """
    Agent 2: Supplier & Cost Negotiation Agent
    Queries supplier catalog, evaluates MOQs, bulk discounts, shipping transit, and reliability.
    """
    _, llm, effective_mode = _resolve_runtime(state)
    flagged = [InventoryAnalysis(**item) for item in state["flagged_skus"]]

    selections: list[SupplierSelection] = []
    total_quotes_evaluated = 0
    bulk_discounts_captured = 0

    for analysis in flagged:
        sel = evaluate_supplier_quotes(analysis)
        selections.append(sel)
        total_quotes_evaluated += len(sel.evaluated_quotes)
        chosen = sel.evaluated_quotes[0]
        if chosen.discount_applied_pct > 0:
            bulk_discounts_captured += 1

    total_estimated_spend = sum(s.total_line_cost_inr for s in selections)
    avg_reliability = (
        round(sum(s.reliability_score for s in selections) / len(selections), 1)
        if selections
        else 0.0
    )

    fallback_summary = (
        f"Evaluated {total_quotes_evaluated} vendor quotes across {len(selections)} flagged SKUs. "
        f"Balanced expedited transit for CRITICAL items against landed cost and MOQ constraints; "
        f"captured {bulk_discounts_captured} bulk tier discounts with {avg_reliability}% average vendor reliability "
        f"(total quoted basket: ₹{total_estimated_spend:,.0f})."
    )

    summary_text, used_live = invoke_agent_summary(
        llm=llm,
        system_prompt=(
            "You are the Supplier & Cost Negotiation Agent. Summarize vendor selection trade-offs "
            "(cost vs lead-time urgency vs reliability) in 2 concise sentences."
        ),
        user_prompt=(
            f"Selected vendors for {len(selections)} SKUs totaling ₹{total_estimated_spend:,.0f}. "
            f"Bulk discounts applied on {bulk_discounts_captured} lines; avg reliability {avg_reliability}%."
        ),
        fallback_summary=fallback_summary,
        tools=[query_supplier_catalog_tool],
    )

    logs = list(state.get("agent_logs", []))
    logs.append(
        _trace_event(
            agent="Supplier & Cost Negotiator",
            step="Vendor Scoring & Trade-Off Optimization",
            tool_used="query_supplier_catalog_tool",
            summary=summary_text,
            details={
                "flagged_skus_sourced": len(selections),
                "quotes_evaluated": total_quotes_evaluated,
                "bulk_discounts_captured": bulk_discounts_captured,
                "quoted_basket_inr": round(total_estimated_spend, 2),
                "avg_reliability_pct": avg_reliability,
                "llm_active": used_live,
                "mode": effective_mode,
            },
        )
    )

    return {
        "updated_at": utc_now_iso(),
        "supplier_selections": [s.model_dump() for s in selections],
        "agent_logs": logs,
        "status": "RUNNING",
    }


def procurement_compliance_node(state: ProcurementGraphState) -> dict:
    """
    Agent 3: Procurement Execution & Compliance Agent
    Generates structured POs, enforces ₹5,00,000 budget cap, and routes >₹1,00,000 POs to HITL approval.
    """
    _, llm, effective_mode = _resolve_runtime(state)
    analyses = [InventoryAnalysis(**item) for item in state["inventory_analyses"]]
    analyses_by_sku = {a.sku_id: a for a in analyses}
    selections = [SupplierSelection(**item) for item in state["supplier_selections"]]

    budget_limit = float(state.get("budget_limit_inr", 500000.0))
    hitl_threshold = float(state.get("hitl_threshold_inr", 100000.0))

    purchase_orders, budget_summary = generate_and_check_purchase_orders(
        selections=selections,
        analyses_by_sku=analyses_by_sku,
        budget_limit_inr=budget_limit,
        hitl_threshold_inr=hitl_threshold,
        run_id_suffix=state["run_id"].split("-")[-1],
    )

    auto_count = sum(1 for po in purchase_orders if po.status == "AUTO_APPROVED")
    hitl_count = sum(1 for po in purchase_orders if po.status == "PENDING_HITL_APPROVAL")
    deferred_count = sum(1 for po in purchase_orders if po.status == "DEFERRED_BUDGET")

    fallback_summary = (
        f"Generated {len(purchase_orders)} Purchase Orders under ₹{budget_limit:,.0f} cap: "
        f"{auto_count} Auto-Approved (₹{budget_summary.auto_approved_amount_inr:,.0f}), "
        f"{hitl_count} routed to Human-in-the-Loop Approval > ₹{hitl_threshold:,.0f} "
        f"(₹{budget_summary.pending_hitl_amount_inr:,.0f}), and {deferred_count} deferred for budget protection "
        f"(₹{budget_summary.deferred_amount_inr:,.0f})."
    )

    summary_text, used_live = invoke_agent_summary(
        llm=llm,
        system_prompt=(
            "You are the Procurement Execution & Compliance Agent. Summarize PO generation, "
            "budget compliance against the ₹5,00,000 cap, and HITL routing for orders > ₹1,00,000 in 2 sentences."
        ),
        user_prompt=(
            f"POs: {len(purchase_orders)} total | Auto-Approved: {auto_count} | "
            f"Pending HITL: {hitl_count} | Deferred Budget: {deferred_count} | "
            f"Committed+Pending: ₹{budget_summary.committed_and_pending_inr:,.0f} / ₹{budget_limit:,.0f}."
        ),
        fallback_summary=fallback_summary,
        tools=[check_budget_constraint_tool, evaluate_hitl_policy_tool],
    )

    logs = list(state.get("agent_logs", []))
    logs.append(
        _trace_event(
            agent="Procurement & Compliance Agent",
            step="PO Generation, Budget Guard & HITL Routing",
            tool_used="check_budget_constraint_tool + evaluate_hitl_policy_tool",
            summary=summary_text,
            details={
                "total_pos": len(purchase_orders),
                "auto_approved": auto_count,
                "pending_hitl": hitl_count,
                "deferred_budget": deferred_count,
                "utilization_pct": budget_summary.utilization_pct,
                "llm_active": used_live,
                "mode": effective_mode,
            },
        )
    )

    next_status = "AWAITING_HUMAN_APPROVAL" if hitl_count > 0 else "COMPLETED"

    return {
        "updated_at": utc_now_iso(),
        "purchase_orders": [po.model_dump() for po in purchase_orders],
        "budget_summary": budget_summary.model_dump(),
        "agent_logs": logs,
        "status": next_status,
    }


def route_after_compliance(
    state: ProcurementGraphState,
) -> Literal["human_approval_wait", "finalize_procurement"]:
    """Route to HITL checkpoint gate when any PO exceeds ₹1,00,000."""
    pending = any(
        po.get("status") == "PENDING_HITL_APPROVAL"
        for po in state.get("purchase_orders", [])
    )
    return "human_approval_wait" if pending else "finalize_procurement"


def human_approval_wait_node(state: ProcurementGraphState) -> dict:
    """Resumed node executed after all Human-in-the-Loop PO decisions are recorded."""
    pos = [PurchaseOrder(**po) for po in state.get("purchase_orders", [])]
    approved_hitl = sum(1 for po in pos if po.status == "APPROVED")
    rejected_hitl = sum(1 for po in pos if po.status == "REJECTED")

    logs = list(state.get("agent_logs", []))
    logs.append(
        _trace_event(
            agent="Human-in-the-Loop Gate",
            step="Executive Review Completed",
            tool_used="hitl_approval_checkpoint",
            summary=(
                f"All high-value (>₹{float(state.get('hitl_threshold_inr', 100000)):,.0f}) orders reviewed: "
                f"{approved_hitl} Approved, {rejected_hitl} Rejected."
            ),
            details={"approved_hitl": approved_hitl, "rejected_hitl": rejected_hitl},
        )
    )
    return {
        "updated_at": utc_now_iso(),
        "agent_logs": logs,
    }


def finalize_procurement_node(state: ProcurementGraphState) -> dict:
    """Finalizes compliance summary and marks workflow COMPLETED."""
    pos = [PurchaseOrder(**po) for po in state.get("purchase_orders", [])]
    budget_summary = recalculate_budget_summary(
        pos,
        budget_limit_inr=float(state.get("budget_limit_inr", 500000.0)),
        hitl_threshold_inr=float(state.get("hitl_threshold_inr", 100000.0)),
    )
    authorized_count = sum(1 for po in pos if po.status in ("AUTO_APPROVED", "APPROVED"))
    authorized_total = round(
        budget_summary.auto_approved_amount_inr + budget_summary.hitl_approved_amount_inr,
        2,
    )

    logs = list(state.get("agent_logs", []))
    logs.append(
        _trace_event(
            agent="Procurement & Compliance Agent",
            step="Procurement Cycle Finalized",
            tool_used="recalculate_budget_summary",
            summary=(
                f"Cycle complete: {authorized_count} POs authorized for release totaling "
                f"₹{authorized_total:,.0f} ({budget_summary.utilization_pct}% of ₹{budget_summary.budget_limit_inr:,.0f} cap)."
            ),
            details=budget_summary.model_dump(),
        )
    )

    return {
        "updated_at": utc_now_iso(),
        "budget_summary": budget_summary.model_dump(),
        "agent_logs": logs,
        "status": "COMPLETED",
    }


def build_procurement_graph(checkpointer: MemorySaver | None = None):
    """Compile the 3-agent LangGraph StateGraph with HITL checkpointing."""
    memory = checkpointer or MemorySaver()
    builder = StateGraph(ProcurementGraphState)

    builder.add_node("inventory_analyst", inventory_analyst_node)
    builder.add_node("supplier_negotiator", supplier_negotiator_node)
    builder.add_node("procurement_compliance", procurement_compliance_node)
    builder.add_node("human_approval_wait", human_approval_wait_node)
    builder.add_node("finalize_procurement", finalize_procurement_node)

    builder.add_edge(START, "inventory_analyst")
    builder.add_edge("inventory_analyst", "supplier_negotiator")
    builder.add_edge("supplier_negotiator", "procurement_compliance")
    builder.add_conditional_edges(
        "procurement_compliance",
        route_after_compliance,
        {
            "human_approval_wait": "human_approval_wait",
            "finalize_procurement": "finalize_procurement",
        },
    )
    builder.add_edge("human_approval_wait", "finalize_procurement")
    builder.add_edge("finalize_procurement", END)

    return builder.compile(
        checkpointer=memory,
        interrupt_before=["human_approval_wait"],
    )


def create_initial_graph_state(
    run_id: str,
    skus: list[SKUItem],
    mode_used: str,
    budget_limit_inr: float,
    hitl_threshold_inr: float,
    target_cover_days: int = 15,
) -> ProcurementGraphState:
    now = utc_now_iso()
    return {
        "run_id": run_id,
        "created_at": now,
        "updated_at": now,
        "mode_used": mode_used,
        "budget_limit_inr": budget_limit_inr,
        "hitl_threshold_inr": hitl_threshold_inr,
        "target_cover_days": target_cover_days,
        "skus": [s.model_dump() for s in skus],
        "inventory_analyses": [],
        "flagged_skus": [],
        "supplier_selections": [],
        "purchase_orders": [],
        "budget_summary": recalculate_budget_summary([], budget_limit_inr, hitl_threshold_inr).model_dump(),
        "agent_logs": [
            _trace_event(
                agent="Orchestrator",
                step="Workflow Initialized",
                summary=(
                    f"Started 3-agent LangGraph optimization run {run_id} in '{mode_used}' mode "
                    f"for {len(skus)} SKUs (Budget Cap: ₹{budget_limit_inr:,.0f}, HITL > ₹{hitl_threshold_inr:,.0f})."
                ),
            )
        ],
        "status": "RUNNING",
        "error": None,
    }
