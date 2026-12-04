"""End-to-end tests for LangGraph 3-agent procurement workflow and FastAPI endpoints."""

from fastapi.testclient import TestClient

from app.main import app
from app.tools import (
    calculate_inventory_metrics,
    evaluate_supplier_quotes,
    load_default_inventory,
    parse_inventory_csv,
)

client = TestClient(app)


def test_default_dataset_has_12_skus():
    skus = load_default_inventory()
    assert len(skus) == 12
    categories = {s.category for s in skus}
    assert {"Bearings", "CNC Inserts", "Steel Coils", "Lubricants", "Sensors"} == categories


def test_inventory_analyst_flags_stockout_risks():
    skus = load_default_inventory()
    analyses = calculate_inventory_metrics(skus, target_cover_days=15)
    assert len(analyses) == 12

    by_id = {a.sku_id: a for a in analyses}
    # Critical items below lead-time demand
    assert by_id["SKU-BRG-001"].risk_tier == "CRITICAL"
    assert by_id["SKU-CNC-003"].risk_tier == "CRITICAL"
    assert by_id["SKU-STL-005"].risk_tier == "CRITICAL"
    # Healthy items not flagged
    assert by_id["SKU-BRG-002"].risk_tier == "HEALTHY"
    assert by_id["SKU-BRG-002"].flagged_for_reorder is False
    assert by_id["SKU-SNS-012"].risk_tier == "MODERATE"
    assert by_id["SKU-SNS-012"].flagged_for_reorder is False


def test_supplier_negotiator_respects_urgency_and_discounts():
    skus = load_default_inventory()
    analyses = {a.sku_id: a for a in calculate_inventory_metrics(skus, target_cover_days=15)}
    selection = evaluate_supplier_quotes(analyses["SKU-STL-005"])
    # For CRITICAL steel coils (10d lead time), should prefer fast regional Pune/Mumbai vendor over 11d Jamshedpur
    assert selection.shipping_days <= 4
    assert selection.effective_order_qty >= selection.requested_qty
    assert len(selection.evaluated_quotes) == 3


def test_full_api_workflow_and_hitl_resolution():
    # Ensure default inventory
    res_reset = client.post("/api/inventory/reset")
    assert res_reset.status_code == 200
    assert len(res_reset.json()) == 12

    # Health check should report mock mode when no API key is configured
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["resolved_mode"] in ("mock", "openai", "gemini")
    assert health["budget_limit_inr"] == 500000.0
    assert health["hitl_threshold_inr"] == 100000.0

    # Run 3-agent optimizer in mock mode
    run_res = client.post("/api/runs", json={"mode_override": "mock"})
    assert run_res.status_code == 200
    data = run_res.json()

    assert data["mode_used"] == "mock"
    assert data["status"] == "AWAITING_HUMAN_APPROVAL"
    assert len(data["inventory_analyses"]) == 12
    assert len(data["flagged_skus"]) >= 6
    assert len(data["purchase_orders"]) == len(data["flagged_skus"])

    budget = data["budget_summary"]
    assert budget["budget_compliant"] is True
    assert budget["committed_and_pending_inr"] <= 500000.0

    hitl_pos = [po for po in data["purchase_orders"] if po["status"] == "PENDING_HITL_APPROVAL"]
    auto_pos = [po for po in data["purchase_orders"] if po["status"] == "AUTO_APPROVED"]
    assert len(hitl_pos) >= 1
    assert len(auto_pos) >= 1
    for po in hitl_pos:
        assert po["total_amount_inr"] > 100000.0
    for po in auto_pos:
        assert po["total_amount_inr"] <= 100000.0

    # Approve first HITL PO, Reject others to test budget release & graph completion
    run_id = data["run_id"]
    for idx, po in enumerate(hitl_pos):
        decision = "APPROVE" if idx == 0 else "REJECT"
        dec_res = client.post(
            f"/api/runs/{run_id}/orders/{po['po_number']}/decision",
            json={
                "decision": decision,
                "reviewer_name": "VP Operations",
                "notes": f"Test {decision}",
            },
        )
        assert dec_res.status_code == 200
        updated = dec_res.json()

    assert updated["status"] == "COMPLETED"
    assert updated["budget_summary"]["pending_hitl_amount_inr"] == 0.0

    # Reallocate deferred items if any were deferred
    deferred = [po for po in updated["purchase_orders"] if po["status"] == "DEFERRED_BUDGET"]
    if deferred:
        realloc_res = client.post(f"/api/runs/{run_id}/reallocate")
        assert realloc_res.status_code == 200


def test_csv_upload_validation():
    csv_payload = (
        "sku_id,name,category,unit,current_stock,lead_time_days,daily_consumption,demand_std_dev\n"
        "SKU-TST-01,Test Bearing,Bearings,pcs,10,5,4,1.0\n"
    )
    parsed = parse_inventory_csv(csv_payload)
    assert len(parsed) == 1
    assert parsed[0].sku_id == "SKU-TST-01"

    upload_res = client.post(
        "/api/inventory/upload",
        files={"file": ("custom.csv", csv_payload.encode("utf-8"), "text/csv")},
    )
    assert upload_res.status_code == 200
    assert len(upload_res.json()) == 1

    # Reset back to 12 default SKUs
    client.post("/api/inventory/reset")


def test_cors_preflight_headers():
    for origin in ("http://127.0.0.1:5173", "http://localhost:5173"):
        res = client.options(
            "/api/runs",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert res.status_code == 200
        assert res.headers.get("access-control-allow-origin") == origin

