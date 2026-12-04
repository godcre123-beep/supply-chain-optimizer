"""FastAPI server exposing Multi-Agent Supply Chain & Procurement Optimizer APIs."""

from __future__ import annotations

from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from .config import get_settings
from .models import HITLDecisionRequest, RunStateResponse, RunWorkflowRequest, SKUItem
from .service import procurement_service
from .tools import (
    export_inventory_csv,
    load_default_inventory,
    load_supplier_catalog,
    parse_inventory_csv,
    parse_inventory_json,
)

settings = get_settings()

app = FastAPI(
    title="Multi-Agent Supply Chain & Procurement Optimizer",
    version="1.0.0",
    description=(
        "LangGraph 3-Agent Procurement Optimization API with Inventory Risk Analysis, "
        "Multi-Vendor Trade-Off Negotiation, ₹5,00,000 Budget Guard, and >₹1,00,000 HITL Gate."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check() -> dict:
    resolved_mode = settings.resolve_llm_mode()
    return {
        "status": "ok",
        "version": "1.0.0",
        "configured_provider": settings.llm_provider,
        "resolved_mode": resolved_mode,
        "budget_limit_inr": settings.budget_limit_inr,
        "hitl_threshold_inr": settings.hitl_threshold_inr,
        "default_sku_count": len(load_default_inventory()),
    }


@app.get("/api/inventory", response_model=list[SKUItem])
def get_active_inventory() -> list[SKUItem]:
    return procurement_service.get_active_inventory()


@app.get("/api/inventory/default", response_model=list[SKUItem])
def get_default_inventory() -> list[SKUItem]:
    return load_default_inventory()


@app.post("/api/inventory/reset", response_model=list[SKUItem])
def reset_inventory() -> list[SKUItem]:
    return procurement_service.reset_default_inventory()


@app.get("/api/inventory/template.csv", response_class=PlainTextResponse)
def download_inventory_template() -> PlainTextResponse:
    csv_text = export_inventory_csv(load_default_inventory())
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=industrial_skus_template.csv"},
    )


@app.post("/api/inventory/upload", response_model=list[SKUItem])
async def upload_inventory(file: UploadFile = File(...)) -> list[SKUItem]:
    raw_bytes = await file.read()
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded CSV or JSON.") from exc

    filename = (file.filename or "").lower()
    try:
        if filename.endswith(".json") or content.lstrip().startswith(("[", "{")):
            skus = parse_inventory_json(content)
        else:
            skus = parse_inventory_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse inventory dataset: {exc}") from exc

    return procurement_service.set_active_inventory(skus)


@app.get("/api/suppliers")
def get_suppliers(sku_id: Optional[str] = Query(default=None)) -> list[dict]:
    catalog = load_supplier_catalog()
    if sku_id:
        catalog = [q for q in catalog if q.sku_id == sku_id]
    return [q.model_dump() for q in catalog]


@app.post("/api/runs", response_model=RunStateResponse)
def create_optimization_run(request: Optional[RunWorkflowRequest] = None) -> RunStateResponse:
    return procurement_service.start_run(request)


@app.get("/api/runs", response_model=list[RunStateResponse])
def list_optimization_runs() -> list[RunStateResponse]:
    return procurement_service.list_runs()


@app.get("/api/runs/{run_id}", response_model=RunStateResponse)
def get_optimization_run(run_id: str) -> RunStateResponse:
    try:
        return procurement_service.get_run(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/runs/{run_id}/orders/{po_number}/decision", response_model=RunStateResponse)
def submit_hitl_decision(
    run_id: str,
    po_number: str,
    decision_req: HITLDecisionRequest,
) -> RunStateResponse:
    try:
        return procurement_service.record_hitl_decision(run_id, po_number, decision_req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/runs/{run_id}/reallocate", response_model=RunStateResponse)
def reallocate_deferred_orders(run_id: str) -> RunStateResponse:
    try:
        return procurement_service.reallocate_deferred_orders(run_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
