"""Workflow orchestration service managing LangGraph checkpoints and HITL state."""

from __future__ import annotations

import threading
import uuid
from typing import Optional

from langgraph.checkpoint.memory import MemorySaver

from .config import get_settings
from .graph import _trace_event, build_procurement_graph, create_initial_graph_state
from .models import (
    HITLDecisionRequest,
    PurchaseOrder,
    RunStateResponse,
    RunWorkflowRequest,
    SKUItem,
)
from .tools import load_default_inventory, recalculate_budget_summary, utc_now_iso


class ProcurementService:
    """Thread-safe coordinator over LangGraph MemorySaver runs and active SKU dataset."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._checkpointer = MemorySaver()
        self._graph = build_procurement_graph(self._checkpointer)
        self._run_ids: list[str] = []
        self._active_inventory: list[SKUItem] = load_default_inventory()

    def get_active_inventory(self) -> list[SKUItem]:
        with self._lock:
            return list(self._active_inventory)

    def set_active_inventory(self, skus: list[SKUItem]) -> list[SKUItem]:
        with self._lock:
            self._active_inventory = list(skus)
            return list(self._active_inventory)

    def reset_default_inventory(self) -> list[SKUItem]:
        with self._lock:
            self._active_inventory = load_default_inventory()
            return list(self._active_inventory)

    def _config(self, run_id: str) -> dict:
        return {"configurable": {"thread_id": run_id}}

    def _snapshot_to_response(self, state: dict) -> RunStateResponse:
        return RunStateResponse(
            run_id=state["run_id"],
            created_at=state["created_at"],
            updated_at=state["updated_at"],
            mode_used=state["mode_used"],
            status=state["status"],
            skus=state["skus"],
            inventory_analyses=state["inventory_analyses"],
            flagged_skus=state["flagged_skus"],
            supplier_selections=state["supplier_selections"],
            purchase_orders=state["purchase_orders"],
            budget_summary=state["budget_summary"],
            agent_logs=state["agent_logs"],
            error=state.get("error"),
        )

    def start_run(self, request: Optional[RunWorkflowRequest] = None) -> RunStateResponse:
        settings = get_settings()
        req = request or RunWorkflowRequest()

        with self._lock:
            skus = list(req.skus) if req.skus else list(self._active_inventory)
            if req.skus:
                self._active_inventory = list(req.skus)

            budget_limit = float(req.budget_limit_inr or settings.budget_limit_inr)
            hitl_threshold = float(req.hitl_threshold_inr or settings.hitl_threshold_inr)

            if req.mode_override and req.mode_override != "auto":
                # Still safely degrade to mock if selected provider lacks a key
                if req.mode_override == "openai" and not settings.openai_api_key.strip():
                    mode_used = "mock"
                elif req.mode_override == "gemini" and not settings.google_api_key.strip():
                    mode_used = "mock"
                else:
                    mode_used = req.mode_override
            else:
                mode_used = settings.resolve_llm_mode()

            run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
            initial_state = create_initial_graph_state(
                run_id=run_id,
                skus=skus,
                mode_used=mode_used,
                budget_limit_inr=budget_limit,
                hitl_threshold_inr=hitl_threshold,
                target_cover_days=settings.target_cover_days,
            )

            config = self._config(run_id)
            self._graph.invoke(initial_state, config=config)
            snapshot = self._graph.get_state(config)
            self._run_ids.insert(0, run_id)
            return self._snapshot_to_response(snapshot.values)

    def list_runs(self) -> list[RunStateResponse]:
        with self._lock:
            results: list[RunStateResponse] = []
            for run_id in self._run_ids:
                snap = self._graph.get_state(self._config(run_id))
                if snap and snap.values:
                    results.append(self._snapshot_to_response(snap.values))
            return results

    def get_run(self, run_id: str) -> RunStateResponse:
        with self._lock:
            snap = self._graph.get_state(self._config(run_id))
            if not snap or not snap.values:
                raise KeyError(f"Run '{run_id}' not found.")
            return self._snapshot_to_response(snap.values)

    def record_hitl_decision(
        self,
        run_id: str,
        po_number: str,
        decision_req: HITLDecisionRequest,
    ) -> RunStateResponse:
        with self._lock:
            config = self._config(run_id)
            snap = self._graph.get_state(config)
            if not snap or not snap.values:
                raise KeyError(f"Run '{run_id}' not found.")

            state = dict(snap.values)
            pos = [PurchaseOrder(**po) for po in state["purchase_orders"]]
            target_po = next((po for po in pos if po.po_number == po_number), None)
            if target_po is None:
                raise KeyError(f"Purchase Order '{po_number}' not found in run '{run_id}'.")
            if target_po.status != "PENDING_HITL_APPROVAL":
                raise ValueError(
                    f"Purchase Order '{po_number}' is in status '{target_po.status}', "
                    "not 'PENDING_HITL_APPROVAL'."
                )

            now = utc_now_iso()
            new_status = "APPROVED" if decision_req.decision == "APPROVE" else "REJECTED"
            target_po.status = new_status
            target_po.reviewed_by = decision_req.reviewer_name
            target_po.reviewed_at = now
            target_po.reviewer_notes = decision_req.notes or (
                "Approved by procurement authority" if new_status == "APPROVED" else "Rejected during HITL review"
            )

            budget_summary = recalculate_budget_summary(
                pos,
                budget_limit_inr=float(state["budget_limit_inr"]),
                hitl_threshold_inr=float(state["hitl_threshold_inr"]),
            )

            logs = list(state.get("agent_logs", []))
            logs.append(
                _trace_event(
                    agent="Human-in-the-Loop Gate",
                    step=f"PO {po_number} {new_status}",
                    tool_used="hitl_decision_endpoint",
                    summary=(
                        f"{decision_req.reviewer_name} {new_status.lower()} {po_number} "
                        f"({target_po.sku_id}, ₹{target_po.total_amount_inr:,.0f}). "
                        f"Notes: {target_po.reviewer_notes}"
                    ),
                    details={
                        "po_number": po_number,
                        "decision": decision_req.decision,
                        "amount_inr": target_po.total_amount_inr,
                        "remaining_budget_inr": budget_summary.remaining_budget_inr,
                    },
                )
            )

            still_pending = any(po.status == "PENDING_HITL_APPROVAL" for po in pos)
            self._graph.update_state(
                config,
                {
                    "updated_at": now,
                    "purchase_orders": [po.model_dump() for po in pos],
                    "budget_summary": budget_summary.model_dump(),
                    "agent_logs": logs,
                    "status": "AWAITING_HUMAN_APPROVAL" if still_pending else "RUNNING",
                },
            )

            if not still_pending and snap.next:
                # Resume paused LangGraph checkpoint through human_approval_wait -> finalize_procurement -> END
                self._graph.invoke(None, config=config)

            final_snap = self._graph.get_state(config)
            return self._snapshot_to_response(final_snap.values)

    def reallocate_deferred_orders(self, run_id: str) -> RunStateResponse:
        """Re-check DEFERRED_BUDGET POs against newly freed budget (e.g., after a HITL rejection)."""
        with self._lock:
            config = self._config(run_id)
            snap = self._graph.get_state(config)
            if not snap or not snap.values:
                raise KeyError(f"Run '{run_id}' not found.")

            state = dict(snap.values)
            pos = [PurchaseOrder(**po) for po in state["purchase_orders"]]
            budget_limit = float(state["budget_limit_inr"])
            hitl_threshold = float(state["hitl_threshold_inr"])

            current_summary = recalculate_budget_summary(pos, budget_limit, hitl_threshold)
            remaining = current_summary.remaining_budget_inr
            promoted: list[str] = []

            for po in pos:
                if po.status == "DEFERRED_BUDGET" and po.total_amount_inr <= remaining:
                    remaining = round(remaining - po.total_amount_inr, 2)
                    if po.total_amount_inr > hitl_threshold:
                        po.status = "PENDING_HITL_APPROVAL"
                        po.requires_hitl = True
                        po.compliance_reason = (
                            f"Promoted from deferred queue: fits remaining budget, routed to HITL "
                            f"(> ₹{hitl_threshold:,.0f})."
                        )
                    else:
                        po.status = "AUTO_APPROVED"
                        po.requires_hitl = False
                        po.compliance_reason = (
                            f"Promoted from deferred queue and auto-approved within freed budget "
                            f"(<= ₹{hitl_threshold:,.0f})."
                        )
                    promoted.append(po.po_number)

            new_summary = recalculate_budget_summary(pos, budget_limit, hitl_threshold)
            now = utc_now_iso()
            logs = list(state.get("agent_logs", []))
            logs.append(
                _trace_event(
                    agent="Procurement & Compliance Agent",
                    step="Budget Re-allocation Pass",
                    tool_used="check_budget_constraint_tool",
                    summary=(
                        f"Re-evaluated deferred orders against ₹{current_summary.remaining_budget_inr:,.0f} "
                        f"remaining budget: promoted {len(promoted)} PO(s) ({', '.join(promoted) or 'none'})."
                    ),
                    details={"promoted_pos": promoted, "remaining_budget_inr": new_summary.remaining_budget_inr},
                )
            )

            has_pending = any(po.status == "PENDING_HITL_APPROVAL" for po in pos)
            self._graph.update_state(
                config,
                {
                    "updated_at": now,
                    "purchase_orders": [po.model_dump() for po in pos],
                    "budget_summary": new_summary.model_dump(),
                    "agent_logs": logs,
                    "status": "AWAITING_HUMAN_APPROVAL" if has_pending else "COMPLETED",
                },
            )
            updated_snap = self._graph.get_state(config)
            return self._snapshot_to_response(updated_snap.values)


procurement_service = ProcurementService()
