"""Pydantic domain schemas and LangGraph shared state definitions."""

from __future__ import annotations

from typing import Literal, Optional, TypedDict
from pydantic import BaseModel, Field


RiskTier = Literal["CRITICAL", "HIGH", "MODERATE", "HEALTHY"]
POStatus = Literal[
    "AUTO_APPROVED",
    "PENDING_HITL_APPROVAL",
    "APPROVED",
    "REJECTED",
    "DEFERRED_BUDGET",
]
RunStatus = Literal[
    "IDLE",
    "RUNNING",
    "AWAITING_HUMAN_APPROVAL",
    "COMPLETED",
    "FAILED",
]


class SKUItem(BaseModel):
    sku_id: str = Field(..., min_length=2, description="Unique SKU identifier")
    name: str = Field(..., min_length=2, description="Industrial component name")
    category: str = Field(..., description="Bearings, CNC Inserts, Steel Coils, Lubricants, Sensors")
    unit: str = Field(default="pcs", description="Unit of measure")
    current_stock: float = Field(..., ge=0)
    lead_time_days: int = Field(..., ge=1, le=180)
    daily_consumption: float = Field(..., gt=0)
    demand_std_dev: float = Field(default=0.0, ge=0)
    warehouse_location: str = Field(default="WH-Pune-01")
    unit_cost_estimate_inr: float = Field(default=0.0, ge=0)


class InventoryAnalysis(BaseModel):
    sku_id: str
    name: str
    category: str
    unit: str
    current_stock: float
    lead_time_days: int
    daily_consumption: float
    safety_stock: int
    reorder_point: int
    days_of_supply: float
    net_deficit_to_rop: float
    recommended_order_qty: int
    risk_tier: RiskTier
    flagged_for_reorder: bool
    analyst_notes: str


class SupplierQuote(BaseModel):
    vendor_id: str
    vendor_name: str
    location: str
    sku_id: str
    unit_price_inr: float
    moq: int
    shipping_days: int
    reliability_score: float = Field(..., ge=0, le=100)
    bulk_discount_threshold: int = 0
    bulk_discount_pct: float = 0.0
    payment_terms: str = "Net 30"


class EvaluatedQuote(BaseModel):
    vendor_id: str
    vendor_name: str
    location: str
    unit_price_inr: float
    effective_unit_price_inr: float
    moq: int
    order_qty: int
    shipping_days: int
    reliability_score: float
    total_cost_inr: float
    composite_score: float
    discount_applied_pct: float
    payment_terms: str
    meets_lead_time: bool


class SupplierSelection(BaseModel):
    sku_id: str
    sku_name: str
    risk_tier: RiskTier
    requested_qty: int
    selected_vendor_id: str
    selected_vendor_name: str
    selected_unit_price_inr: float
    effective_order_qty: int
    total_line_cost_inr: float
    shipping_days: int
    reliability_score: float
    payment_terms: str
    negotiation_rationale: str
    evaluated_quotes: list[EvaluatedQuote]


class PurchaseOrder(BaseModel):
    po_number: str
    sku_id: str
    sku_name: str
    category: str
    unit: str
    vendor_id: str
    vendor_name: str
    quantity: int
    unit_price_inr: float
    total_amount_inr: float
    shipping_days: int
    payment_terms: str
    risk_tier: RiskTier
    status: POStatus
    requires_hitl: bool
    compliance_reason: str
    created_at: str
    reviewed_by: Optional[str] = None
    reviewed_at: Optional[str] = None
    reviewer_notes: Optional[str] = None


class BudgetSummary(BaseModel):
    budget_limit_inr: float
    hitl_threshold_inr: float
    auto_approved_amount_inr: float
    hitl_approved_amount_inr: float
    pending_hitl_amount_inr: float
    committed_and_pending_inr: float
    deferred_amount_inr: float
    rejected_amount_inr: float
    remaining_budget_inr: float
    utilization_pct: float
    budget_compliant: bool


class AgentTraceEvent(BaseModel):
    timestamp: str
    agent: str
    step: str
    tool_used: Optional[str] = None
    summary: str
    details: dict = Field(default_factory=dict)


class RunWorkflowRequest(BaseModel):
    skus: Optional[list[SKUItem]] = None
    budget_limit_inr: Optional[float] = Field(default=None, gt=0)
    hitl_threshold_inr: Optional[float] = Field(default=None, gt=0)
    mode_override: Optional[Literal["auto", "mock", "openai", "gemini"]] = None


class HITLDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    reviewer_name: str = Field(default="Plant Procurement Lead", min_length=1)
    notes: str = Field(default="")


class RunStateResponse(BaseModel):
    run_id: str
    created_at: str
    updated_at: str
    mode_used: Literal["openai", "gemini", "mock"]
    status: RunStatus
    skus: list[SKUItem]
    inventory_analyses: list[InventoryAnalysis]
    flagged_skus: list[InventoryAnalysis]
    supplier_selections: list[SupplierSelection]
    purchase_orders: list[PurchaseOrder]
    budget_summary: BudgetSummary
    agent_logs: list[AgentTraceEvent]
    error: Optional[str] = None


class ProcurementGraphState(TypedDict):
    """LangGraph shared state passed across the 3 autonomous agents."""

    run_id: str
    created_at: str
    updated_at: str
    mode_used: str
    budget_limit_inr: float
    hitl_threshold_inr: float
    target_cover_days: int
    skus: list[dict]
    inventory_analyses: list[dict]
    flagged_skus: list[dict]
    supplier_selections: list[dict]
    purchase_orders: list[dict]
    budget_summary: dict
    agent_logs: list[dict]
    status: str
    error: Optional[str]
