"""Domain tools used by the 3 specialized procurement agents."""

from __future__ import annotations

import csv
import io
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from langchain_core.tools import tool

from .models import (
    BudgetSummary,
    EvaluatedQuote,
    InventoryAnalysis,
    PurchaseOrder,
    RiskTier,
    SKUItem,
    SupplierQuote,
    SupplierSelection,
)

DATA_DIR = Path(__file__).resolve().parent / "data"
SAMPLE_INVENTORY_PATH = DATA_DIR / "sample_inventory.json"
SUPPLIER_CATALOG_PATH = DATA_DIR / "supplier_catalog.json"

RISK_PRIORITY = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "HEALTHY": 3}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_default_inventory() -> list[SKUItem]:
    """Load the pre-packaged 12 industrial manufacturing SKUs."""
    raw = json.loads(SAMPLE_INVENTORY_PATH.read_text(encoding="utf-8"))
    return [SKUItem(**item) for item in raw]


def load_supplier_catalog() -> list[SupplierQuote]:
    """Load the mock supplier catalog across all industrial SKUs."""
    raw = json.loads(SUPPLIER_CATALOG_PATH.read_text(encoding="utf-8"))
    return [SupplierQuote(**item) for item in raw]


def parse_inventory_csv(content: str) -> list[SKUItem]:
    """Parse an uploaded CSV string into validated SKUItem models."""
    reader = csv.DictReader(io.StringIO(content.strip()))
    required_cols = {
        "sku_id",
        "name",
        "category",
        "current_stock",
        "lead_time_days",
        "daily_consumption",
    }
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or missing a header row.")
    missing = required_cols - {col.strip() for col in reader.fieldnames}
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing))}")

    items: list[SKUItem] = []
    for idx, row in enumerate(reader, start=2):
        normalized = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
        if not normalized.get("sku_id"):
            continue
        try:
            items.append(
                SKUItem(
                    sku_id=normalized["sku_id"],
                    name=normalized["name"],
                    category=normalized["category"],
                    unit=normalized.get("unit") or "pcs",
                    current_stock=float(normalized["current_stock"]),
                    lead_time_days=int(float(normalized["lead_time_days"])),
                    daily_consumption=float(normalized["daily_consumption"]),
                    demand_std_dev=float(normalized.get("demand_std_dev") or 0.0),
                    warehouse_location=normalized.get("warehouse_location") or "WH-Main-01",
                    unit_cost_estimate_inr=float(normalized.get("unit_cost_estimate_inr") or 0.0),
                )
            )
        except Exception as exc:
            raise ValueError(f"Invalid row {idx} in CSV: {exc}") from exc

    if not items:
        raise ValueError("No valid SKU rows found in CSV.")
    return items


def parse_inventory_json(content: str) -> list[SKUItem]:
    """Parse an uploaded JSON string into validated SKUItem models."""
    parsed = json.loads(content)
    if isinstance(parsed, dict) and "skus" in parsed:
        parsed = parsed["skus"]
    if not isinstance(parsed, list) or not parsed:
        raise ValueError("JSON payload must be a non-empty array of SKU objects.")
    return [SKUItem(**item) for item in parsed]


def export_inventory_csv(skus: Iterable[SKUItem]) -> str:
    """Serialize SKU items to CSV for template downloads."""
    output = io.StringIO()
    fieldnames = [
        "sku_id",
        "name",
        "category",
        "unit",
        "current_stock",
        "lead_time_days",
        "daily_consumption",
        "demand_std_dev",
        "warehouse_location",
        "unit_cost_estimate_inr",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for sku in skus:
        writer.writerow(sku.model_dump())
    return output.getvalue()


def calculate_inventory_metrics(
    skus: list[SKUItem],
    target_cover_days: int = 15,
) -> list[InventoryAnalysis]:
    """
    Agent 1 core deterministic tool:
    - Safety Stock = max(ceil(1.65 * std_dev * sqrt(L)), ceil(0.30 * d * L))
    - Reorder Point (ROP) = ceil(d * L) + Safety Stock
    - Risk Tier:
        CRITICAL: current_stock <= d * L (stockout occurs before replenishment arrives)
        HIGH:     current_stock <= ROP (consuming safety stock; trigger reorder)
        MODERATE: current_stock <= ROP * 1.15 (watch buffer)
        HEALTHY:  current_stock > ROP * 1.15
    """
    analyses: list[InventoryAnalysis] = []

    for sku in skus:
        lead_demand = sku.daily_consumption * sku.lead_time_days
        statistical_ss = math.ceil(1.65 * sku.demand_std_dev * math.sqrt(sku.lead_time_days))
        policy_floor_ss = math.ceil(0.30 * lead_demand)
        safety_stock = max(1, statistical_ss, policy_floor_ss)
        reorder_point = math.ceil(lead_demand) + safety_stock
        days_of_supply = round(sku.current_stock / sku.daily_consumption, 1)
        net_deficit_to_rop = round(reorder_point - sku.current_stock, 2)

        if sku.current_stock <= lead_demand:
            risk_tier: RiskTier = "CRITICAL"
            flagged = True
            note = (
                f"Imminent stockout: {days_of_supply}d cover is below {sku.lead_time_days}d "
                f"supplier lead time (stock {sku.current_stock} <= lead demand {math.ceil(lead_demand)})."
            )
        elif sku.current_stock <= reorder_point:
            risk_tier = "HIGH"
            flagged = True
            note = (
                f"Breached ROP ({reorder_point} {sku.unit}): stock ({sku.current_stock}) is "
                f"drawing down safety stock ({safety_stock} {sku.unit})."
            )
        elif sku.current_stock <= reorder_point * 1.15:
            risk_tier = "MODERATE"
            flagged = False
            note = (
                f"Watch zone: {days_of_supply}d cover sits within 15% above ROP ({reorder_point}). "
                f"Monitor daily burn."
            )
        else:
            risk_tier = "HEALTHY"
            flagged = False
            note = f"Healthy buffer: {days_of_supply}d cover comfortably exceeds ROP ({reorder_point})."

        if flagged:
            target_stock = sku.daily_consumption * target_cover_days + safety_stock
            recommended_qty = max(1, math.ceil(target_stock - sku.current_stock))
        else:
            recommended_qty = 0

        analyses.append(
            InventoryAnalysis(
                sku_id=sku.sku_id,
                name=sku.name,
                category=sku.category,
                unit=sku.unit,
                current_stock=sku.current_stock,
                lead_time_days=sku.lead_time_days,
                daily_consumption=sku.daily_consumption,
                safety_stock=safety_stock,
                reorder_point=reorder_point,
                days_of_supply=days_of_supply,
                net_deficit_to_rop=net_deficit_to_rop,
                recommended_order_qty=recommended_qty,
                risk_tier=risk_tier,
                flagged_for_reorder=flagged,
                analyst_notes=note,
            )
        )

    analyses.sort(key=lambda a: (RISK_PRIORITY[a.risk_tier], a.days_of_supply))
    return analyses


def query_supplier_catalog(sku_id: str) -> list[SupplierQuote]:
    """Return all catalog quotes matching an SKU ID."""
    catalog = load_supplier_catalog()
    return [q for q in catalog if q.sku_id == sku_id]


def evaluate_supplier_quotes(analysis: InventoryAnalysis) -> SupplierSelection:
    """
    Agent 2 core deterministic optimization tool:
    Evaluates all suppliers for a flagged SKU on Cost vs. Urgency vs. Reliability.
    """
    quotes = query_supplier_catalog(analysis.sku_id)
    if not quotes:
        # Fallback synthetic vendor if user uploads an unrecognized custom SKU
        fallback_price = max(100.0, round(analysis.recommended_order_qty * 0 + 500.0, 2))
        quotes = [
            SupplierQuote(
                vendor_id="VND-GEN-STD",
                vendor_name="National Industrial Supply Exchange",
                location="Pune, MH",
                sku_id=analysis.sku_id,
                unit_price_inr=fallback_price,
                moq=1,
                shipping_days=max(2, analysis.lead_time_days - 1),
                reliability_score=92.0,
                bulk_discount_threshold=50,
                bulk_discount_pct=2.0,
                payment_terms="Net 30",
            )
        ]

    # Pre-compute total cost for normalization across candidates
    prelim: list[tuple[SupplierQuote, int, float, float, float]] = []
    for q in quotes:
        order_qty = max(analysis.recommended_order_qty, q.moq)
        discount_pct = q.bulk_discount_pct if (q.bulk_discount_threshold > 0 and order_qty >= q.bulk_discount_threshold) else 0.0
        eff_price = round(q.unit_price_inr * (1.0 - discount_pct / 100.0), 2)
        total_cost = round(eff_price * order_qty, 2)
        prelim.append((q, order_qty, eff_price, total_cost, discount_pct))

    costs = [item[3] for item in prelim]
    min_cost, max_cost = min(costs), max(costs)
    days_list = [item[0].shipping_days for item in prelim]
    min_days, max_days = min(days_list), max(days_list)

    # Dynamic weights based on urgency
    if analysis.risk_tier == "CRITICAL":
        w_cost, w_speed, w_rel = 0.25, 0.45, 0.30
    else:
        w_cost, w_speed, w_rel = 0.45, 0.25, 0.30

    evaluated: list[EvaluatedQuote] = []
    for q, order_qty, eff_price, total_cost, discount_pct in prelim:
        cost_score = 1.0 if max_cost == min_cost else 1.0 - (total_cost - min_cost) / (max_cost - min_cost)
        speed_score = 1.0 if max_days == min_days else 1.0 - (q.shipping_days - min_days) / (max_days - min_days)
        rel_score = q.reliability_score / 100.0

        # Penalize suppliers whose shipping exceeds target lead time on CRITICAL SKUs
        meets_lead_time = q.shipping_days <= analysis.lead_time_days
        sla_bonus = 0.12 if (analysis.risk_tier == "CRITICAL" and meets_lead_time) else 0.0
        moq_penalty = 0.08 if order_qty > analysis.recommended_order_qty * 1.25 else 0.0

        composite = round((w_cost * cost_score + w_speed * speed_score + w_rel * rel_score + sla_bonus - moq_penalty) * 100, 1)
        evaluated.append(
            EvaluatedQuote(
                vendor_id=q.vendor_id,
                vendor_name=q.vendor_name,
                location=q.location,
                unit_price_inr=q.unit_price_inr,
                effective_unit_price_inr=eff_price,
                moq=q.moq,
                order_qty=order_qty,
                shipping_days=q.shipping_days,
                reliability_score=q.reliability_score,
                total_cost_inr=total_cost,
                composite_score=composite,
                discount_applied_pct=discount_pct,
                payment_terms=q.payment_terms,
                meets_lead_time=meets_lead_time,
            )
        )

    evaluated.sort(key=lambda e: (-e.composite_score, e.total_cost_inr))
    winner = evaluated[0]

    runner_up_note = ""
    if len(evaluated) > 1:
        alt = evaluated[1]
        runner_up_note = (
            f" Outscored {alt.vendor_name} (score {alt.composite_score}, "
            f"{alt.shipping_days}d ship, ₹{alt.total_cost_inr:,.0f})."
        )

    discount_note = (
        f" Applied {winner.discount_applied_pct:.1f}% bulk tier discount."
        if winner.discount_applied_pct > 0
        else ""
    )

    rationale = (
        f"Selected {winner.vendor_name} ({winner.location}) with composite score {winner.composite_score}/100 "
        f"for {analysis.risk_tier} urgency: {winner.shipping_days}d transit "
        f"(vs {analysis.lead_time_days}d SLA), {winner.reliability_score}% on-time reliability, "
        f"effective unit rate ₹{winner.effective_unit_price_inr:,.2f}.{discount_note}{runner_up_note}"
    )

    return SupplierSelection(
        sku_id=analysis.sku_id,
        sku_name=analysis.name,
        risk_tier=analysis.risk_tier,
        requested_qty=analysis.recommended_order_qty,
        selected_vendor_id=winner.vendor_id,
        selected_vendor_name=winner.vendor_name,
        selected_unit_price_inr=winner.effective_unit_price_inr,
        effective_order_qty=winner.order_qty,
        total_line_cost_inr=winner.total_cost_inr,
        shipping_days=winner.shipping_days,
        reliability_score=winner.reliability_score,
        payment_terms=winner.payment_terms,
        negotiation_rationale=rationale,
        evaluated_quotes=evaluated,
    )


def generate_and_check_purchase_orders(
    selections: list[SupplierSelection],
    analyses_by_sku: dict[str, InventoryAnalysis],
    budget_limit_inr: float = 500000.0,
    hitl_threshold_inr: float = 100000.0,
    run_id_suffix: str = "01",
) -> tuple[list[PurchaseOrder], BudgetSummary]:
    """
    Agent 3 core deterministic compliance & PO execution tool:
    - Orders are prioritized by urgency (CRITICAL first, then HIGH) and lowest days of supply.
    - Enforces ₹5,00,000 budget cap across committed (AUTO_APPROVED) + PENDING_HITL_APPROVAL orders.
    - Routes any funded PO > ₹1,00,000 to PENDING_HITL_APPROVAL instead of auto-approving.
    """
    prioritized = sorted(
        selections,
        key=lambda s: (
            RISK_PRIORITY.get(s.risk_tier, 99),
            analyses_by_sku[s.sku_id].days_of_supply if s.sku_id in analyses_by_sku else 999.0,
        ),
    )

    purchase_orders: list[PurchaseOrder] = []
    running_reserved = 0.0
    now = utc_now_iso()

    for idx, sel in enumerate(prioritized, start=1):
        analysis = analyses_by_sku.get(sel.sku_id)
        category = analysis.category if analysis else "Industrial"
        unit = analysis.unit if analysis else "pcs"
        po_number = f"PO-2026-{run_id_suffix[:4].upper()}-{idx:03d}"
        amount = round(sel.total_line_cost_inr, 2)

        if running_reserved + amount > budget_limit_inr:
            remaining = round(max(0.0, budget_limit_inr - running_reserved), 2)
            status = "DEFERRED_BUDGET"
            requires_hitl = False
            compliance_reason = (
                f"Deferred by Budget Guard: ₹{amount:,.0f} exceeds remaining ₹{remaining:,.0f} "
                f"of ₹{budget_limit_inr:,.0f} cycle cap."
            )
        elif amount > hitl_threshold_inr:
            running_reserved = round(running_reserved + amount, 2)
            status = "PENDING_HITL_APPROVAL"
            requires_hitl = True
            compliance_reason = (
                f"Routed to Human-in-the-Loop Approval: Order value ₹{amount:,.0f} exceeds "
                f"auto-approval limit of ₹{hitl_threshold_inr:,.0f}. Reserved within ₹{budget_limit_inr:,.0f} cap."
            )
        else:
            running_reserved = round(running_reserved + amount, 2)
            status = "AUTO_APPROVED"
            requires_hitl = False
            compliance_reason = (
                f"Auto-approved: Within ₹{hitl_threshold_inr:,.0f} single-PO authority and "
                f"compliant with ₹{budget_limit_inr:,.0f} budget cap."
            )

        purchase_orders.append(
            PurchaseOrder(
                po_number=po_number,
                sku_id=sel.sku_id,
                sku_name=sel.sku_name,
                category=category,
                unit=unit,
                vendor_id=sel.selected_vendor_id,
                vendor_name=sel.selected_vendor_name,
                quantity=sel.effective_order_qty,
                unit_price_inr=sel.selected_unit_price_inr,
                total_amount_inr=amount,
                shipping_days=sel.shipping_days,
                payment_terms=sel.payment_terms,
                risk_tier=sel.risk_tier,
                status=status,
                requires_hitl=requires_hitl,
                compliance_reason=compliance_reason,
                created_at=now,
            )
        )

    summary = recalculate_budget_summary(purchase_orders, budget_limit_inr, hitl_threshold_inr)
    return purchase_orders, summary


def recalculate_budget_summary(
    purchase_orders: list[PurchaseOrder],
    budget_limit_inr: float = 500000.0,
    hitl_threshold_inr: float = 100000.0,
) -> BudgetSummary:
    """Compute live budget metrics across all PO lifecycle statuses."""
    auto_amt = sum(po.total_amount_inr for po in purchase_orders if po.status == "AUTO_APPROVED")
    hitl_app_amt = sum(po.total_amount_inr for po in purchase_orders if po.status == "APPROVED")
    pending_amt = sum(po.total_amount_inr for po in purchase_orders if po.status == "PENDING_HITL_APPROVAL")
    deferred_amt = sum(po.total_amount_inr for po in purchase_orders if po.status == "DEFERRED_BUDGET")
    rejected_amt = sum(po.total_amount_inr for po in purchase_orders if po.status == "REJECTED")

    committed_and_pending = round(auto_amt + hitl_app_amt + pending_amt, 2)
    remaining = round(max(0.0, budget_limit_inr - committed_and_pending), 2)
    utilization_pct = round((committed_and_pending / budget_limit_inr) * 100, 1) if budget_limit_inr > 0 else 0.0

    return BudgetSummary(
        budget_limit_inr=round(budget_limit_inr, 2),
        hitl_threshold_inr=round(hitl_threshold_inr, 2),
        auto_approved_amount_inr=round(auto_amt, 2),
        hitl_approved_amount_inr=round(hitl_app_amt, 2),
        pending_hitl_amount_inr=round(pending_amt, 2),
        committed_and_pending_inr=committed_and_pending,
        deferred_amount_inr=round(deferred_amt, 2),
        rejected_amount_inr=round(rejected_amt, 2),
        remaining_budget_inr=remaining,
        utilization_pct=utilization_pct,
        budget_compliant=committed_and_pending <= budget_limit_inr,
    )


# ---------------------------------------------------------------------------
# LangChain @tool wrappers for live LLM tool-calling mode (OpenAI / Gemini)
# ---------------------------------------------------------------------------

@tool
def calculate_inventory_metrics_tool(skus_json: str, target_cover_days: int = 15) -> str:
    """Calculate safety stock, reorder points, days of supply, and stockout risk flags for SKUs JSON."""
    raw = json.loads(skus_json)
    skus = [SKUItem(**item) for item in raw]
    results = calculate_inventory_metrics(skus, target_cover_days=target_cover_days)
    return json.dumps([r.model_dump() for r in results])


@tool
def query_supplier_catalog_tool(sku_id: str) -> str:
    """Query the industrial supplier catalog for all vendor quotes available for a specific SKU ID."""
    quotes = query_supplier_catalog(sku_id)
    return json.dumps([q.model_dump() for q in quotes])


@tool
def check_budget_constraint_tool(total_committed_inr: float, candidate_order_inr: float, budget_limit_inr: float = 500000.0) -> str:
    """Check whether adding a candidate Purchase Order stays within the ₹5,00,000 procurement budget."""
    projected = round(total_committed_inr + candidate_order_inr, 2)
    within_budget = projected <= budget_limit_inr
    return json.dumps(
        {
            "within_budget": within_budget,
            "projected_total_inr": projected,
            "remaining_after_order_inr": round(max(0.0, budget_limit_inr - projected), 2),
            "budget_limit_inr": budget_limit_inr,
        }
    )


@tool
def evaluate_hitl_policy_tool(order_amount_inr: float, hitl_threshold_inr: float = 100000.0) -> str:
    """Determine if a Purchase Order requires Human-in-the-Loop approval (> ₹1,00,000) or can auto-approve."""
    requires_hitl = order_amount_inr > hitl_threshold_inr
    return json.dumps(
        {
            "requires_hitl": requires_hitl,
            "status": "PENDING_HITL_APPROVAL" if requires_hitl else "AUTO_APPROVED",
            "threshold_inr": hitl_threshold_inr,
        }
    )
