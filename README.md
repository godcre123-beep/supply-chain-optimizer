# ChainPulse AI — Multi-Agent Supply Chain & Procurement Optimizer

[![CI](https://github.com/godcre123-beep/supply-chain-optimizer/actions/workflows/ci.yml/badge.svg)](https://github.com/godcre123-beep/supply-chain-optimizer/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-0.2.62-1C3C3C)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)

A production-ready **Agentic AI Procurement & Supply Chain Operations Platform** powered by **LangGraph**, **FastAPI**, and **React (Vite + Tailwind CSS)**. Three specialized autonomous agents collaborate over a typed shared state to audit warehouse inventory risks, optimize multi-vendor sourcing trade-offs, enforce a **₹5,00,000** cycle budget cap, and pause high-value Purchase Orders (**> ₹1,00,000**) at a stateful **Human-in-the-Loop (HITL)** approval breakpoint.

---

## Problem Statement & Project Overview

Mid-to-large industrial manufacturing plants manage thousands of critical MRO and production SKUs (bearings, carbide CNC inserts, cold-rolled steel coils, synthetic coolants, and industrial sensors). Traditional ERP reorder scripts suffer from four operational gaps:

1. **Reactive Stockouts:** Static min/max thresholds ignore demand volatility ($\sigma$) and supplier lead-time runways, causing unexpected assembly-line stoppages.
2. **Myopic Vendor Selection:** Selecting the lowest unit price without weighting transit SLAs, Minimum Order Quantities (MOQs), bulk tier discounts, and vendor reliability delays critical replenishment.
3. **Uncontrolled Spend & Compliance Risk:** Automated PO generation without a cycle-level budget cap or executive sign-off gate exposes plants to budget overruns and unvetted high-value commitments.
4. **Fragile AI Pipelines:** LLM-dependent demos often fail when API keys are missing or rate-limited.

**ChainPulse AI** solves this with a deterministic-capable **3-agent LangGraph workflow** that ships pre-loaded with **12 realistic industrial manufacturing SKUs**, executes immediately on launch with zero manual uploads, and supports live **Google Gemini / OpenAI tool-calling** with seamless **deterministic Mock-LLM fallback**.

---

## Multi-Agent Architecture

```mermaid
flowchart TD
    UI["React + Vite Operations Dashboard<br/>12 Pre-loaded SKUs / CSV & JSON Upload"] -->|POST /api/runs| API["FastAPI Orchestration Service<br/>LangGraph MemorySaver Checkpointer"]

    API --> STATE[("Shared ProcurementGraphState<br/>skus, analyses, quotes, POs, budget, logs")]

    STATE --> A1["Agent 1: Inventory & Demand Analyst<br/>Safety Stock, ROP & Risk Classification"]
    A1 <-->|bind_tools| T1["Tool: calculate_inventory_metrics_tool"]

    A1 -->|Flagged CRITICAL & HIGH SKUs| A2["Agent 2: Supplier & Cost Negotiator<br/>Cost vs. Urgency & Reliability Scoring"]
    A2 <-->|bind_tools| T2["Tool: query_supplier_catalog_tool"]

    A2 -->|Optimal Vendor Selections| A3["Agent 3: Procurement & Compliance<br/>PO Generation & Policy Enforcement"]
    A3 <-->|bind_tools| T3["Tools: check_budget_constraint_tool<br/>evaluate_hitl_policy_tool"]

    A3 --> COND{"Any Funded PO<br/>> ₹1,00,000?"}

    COND -->|"Yes (PENDING_HITL_APPROVAL)"| HITL[["HITL Breakpoint<br/>interrupt_before: human_approval_wait"]]
    COND -->|"No (All <= ₹1,00,000)"| FIN["Finalize Procurement<br/>Status: COMPLETED"]

    HITL -->|"POST /orders/{po}/decision<br/>APPROVE or REJECT"| RESUME["Resume LangGraph Checkpoint<br/>Recalculate Budget & Audit Log"]
    RESUME -->|"All HITL POs Decided"| FIN
    RESUME -.->|"Optional: POST /reallocate<br/>Promote DEFERRED_BUDGET POs"| A3

    FIN --> ENDNODE(["Cycle Complete & PO Export Ready"])
```

### Agent Responsibilities & Policies

| Agent | Node | Bound Tools | Core Decision Logic |
| :--- | :--- | :--- | :--- |
| **1. Inventory & Demand Analyst** | `inventory_analyst` | `calculate_inventory_metrics_tool` | Computes Safety Stock $\max(\lceil 1.65 \cdot \sigma \cdot \sqrt{L} \rceil, \lceil 0.30 \cdot d \cdot L \rceil)$, Reorder Point $\lceil d \cdot L \rceil + \text{SS}$, and Days of Supply. Flags `CRITICAL` ($\text{stock} \le d \cdot L$) and `HIGH` ($\text{stock} \le \text{ROP}$) SKUs. |
| **2. Supplier & Cost Negotiator** | `supplier_negotiator` | `query_supplier_catalog_tool` | Queries multi-vendor quotes per flagged SKU, enforces MOQs, captures bulk tier discounts, and optimizes weighted Cost vs. Transit SLA vs. Reliability scores (`45%` speed weight on `CRITICAL` vs. `45%` cost weight on `HIGH`). |
| **3. Procurement & Compliance** | `procurement_compliance` | `check_budget_constraint_tool`, `evaluate_hitl_policy_tool` | Prioritizes `CRITICAL` SKUs first under a **₹5,00,000** cycle cap (`DEFERRED_BUDGET` if exceeded), auto-approves POs `<= ₹1,00,000`, and interrupts the graph for **Human-in-the-Loop Approval** on POs `> ₹1,00,000`. |

---

## Live UI Previews

### 3-Agent Pipeline, Budget Guard & Human-in-the-Loop (HITL) Approval Queue
![ChainPulse AI Dashboard and HITL Queue](docs/screenshots/dashboard-hitl.png)

### Agent 1 — Warehouse SKU Inventory & Stockout Risk Matrix
![Inventory and Stockout Risk Matrix](docs/screenshots/inventory-risk-matrix.png)

---

## Tech Stack

- **Agentic Orchestration:** LangGraph `0.2.62` (`StateGraph`, `MemorySaver` checkpointing, `interrupt_before` HITL gate), LangChain Core, `langchain-google-genai`, `langchain-openai`
- **Backend API:** Python `3.12`, FastAPI `0.115.6`, Pydantic v2, `pydantic-settings`, Uvicorn
- **Frontend UI:** React `18.3`, Vite `7`, Tailwind CSS `3.4`, Lucide Icons, `Intl.NumberFormat('en-IN')` INR formatting
- **Testing & Verification:** Pytest (`FastAPI TestClient`), live HTTP/CORS integration probes

---

## Setup & Local Execution

### 1. Clone & Configure Environment (Optional)

```bash
git clone <your-repo-url>
cd supply-chain-optimizer
cp .env.example .env
```

In `.env`, `LLM_PROVIDER=auto` uses `GOOGLE_API_KEY` or `OPENAI_API_KEY` if set, and automatically falls back to **Deterministic Mock-LLM Mode** when no API key is configured.

### 2. Start the FastAPI Backend

```bash
cd backend
python -m venv .venv

# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8000
```

### 3. Start the React + Vite Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** (or **http://127.0.0.1:5173**). The UI immediately loads the 12 default industrial SKUs and triggers an initial 3-agent optimization run.

---

## API Reference

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Reports resolved LLM mode (`mock`, `gemini`, `openai`), budget cap, and HITL threshold |
| `GET` | `/api/inventory` | Returns active SKU dataset (12 industrial SKUs pre-loaded on boot) |
| `POST` | `/api/inventory/upload` | Uploads custom CSV or JSON SKU dataset with Pydantic validation |
| `GET` | `/api/inventory/template.csv` | Downloads a ready-to-edit CSV template of the 12 default SKUs |
| `POST` | `/api/inventory/reset` | Restores the pre-loaded 12-SKU industrial dataset |
| `GET` | `/api/suppliers` | Queries the mock industrial supplier catalog (filterable by `?sku_id=...`) |
| `POST` | `/api/runs` | Executes the 3-agent LangGraph optimization pipeline |
| `POST` | `/api/runs/{run_id}/orders/{po_number}/decision` | Submits `APPROVE` or `REJECT` for a `> ₹1,00,000` HITL PO and resumes the checkpoint |
| `POST` | `/api/runs/{run_id}/reallocate` | Re-evaluates `DEFERRED_BUDGET` POs if rejections freed budget |

---

## Sample Input & Output Logs

### Sample Input SKU Payload (`backend/app/data/sample_inventory.json`)

```json
[
  {
    "sku_id": "SKU-CNC-003",
    "name": "Sandvik CNMG 120408 Carbide Turning Insert",
    "category": "CNC Inserts",
    "unit": "pcs",
    "current_stock": 110,
    "lead_time_days": 6,
    "daily_consumption": 24,
    "demand_std_dev": 5.0,
    "warehouse_location": "WH-Pune-B1",
    "unit_cost_estimate_inr": 385
  },
  {
    "sku_id": "SKU-STL-005",
    "name": "CRCA Cold Rolled Steel Coil 1.2mm (100kg Strip)",
    "category": "Steel Coils",
    "unit": "100kg coil",
    "current_stock": 14,
    "lead_time_days": 10,
    "daily_consumption": 2,
    "demand_std_dev": 0.45,
    "warehouse_location": "WH-Chakan-S1",
    "unit_cost_estimate_inr": 6400
  }
]
```

### Sample Agent Execution Output (`POST /api/runs` — Observed Default Run)

```json
{
  "run_id": "RUN-56025248",
  "mode_used": "mock",
  "status": "AWAITING_HUMAN_APPROVAL",
  "budget_summary": {
    "budget_limit_inr": 500000.0,
    "hitl_threshold_inr": 100000.0,
    "auto_approved_amount_inr": 108358.2,
    "hitl_approved_amount_inr": 0.0,
    "pending_hitl_amount_inr": 359506.76,
    "committed_and_pending_inr": 467864.96,
    "deferred_amount_inr": 167225.0,
    "remaining_budget_inr": 32135.04,
    "utilization_pct": 93.6,
    "budget_compliant": true
  },
  "agent_logs": [
    {
      "agent": "Inventory & Demand Analyst",
      "step": "Stockout Risk & ROP Audit",
      "tool_used": "calculate_inventory_metrics_tool",
      "summary": "Analyzed 12 industrial SKUs using 95% service-level safety stock (z=1.65) and 15-day target replenishment cover. Flagged 8 SKUs for procurement (5 CRITICAL below lead-time runway, 3 HIGH below ROP)."
    },
    {
      "agent": "Supplier & Cost Negotiator",
      "step": "Vendor Scoring & Trade-Off Optimization",
      "tool_used": "query_supplier_catalog_tool",
      "summary": "Evaluated 24 vendor quotes across 8 flagged SKUs. Balanced expedited transit for CRITICAL items against landed cost and MOQ constraints; captured 6 bulk tier discounts with 97.3% average vendor reliability (total quoted basket: ₹635,090)."
    },
    {
      "agent": "Procurement & Compliance Agent",
      "step": "PO Generation, Budget Guard & HITL Routing",
      "tool_used": "check_budget_constraint_tool + evaluate_hitl_policy_tool",
      "summary": "Generated 8 Purchase Orders under ₹500,000 cap: 2 Auto-Approved (₹108,358), 3 routed to Human-in-the-Loop Approval > ₹100,000 (₹359,507), and 3 deferred for budget protection (₹167,225)."
    }
  ]
}
```

---

## Resume Bullet Points (Tailored for AI Engineering / Agentic AI at Elipis AI)

- **Architected a Stateful Multi-Agent Procurement Engine in LangGraph:** Designed and deployed a 3-agent autonomous workflow (`Inventory Analyst`, `Supplier Negotiator`, `Compliance Officer`) sharing a typed `StateGraph` with tool bindings and `MemorySaver` checkpointing, reducing manual stockout triage across 12+ industrial SKUs to a single automated execution pass.
- **Engineered Production-Grade Human-in-the-Loop (HITL) & Policy Guardrails:** Implemented deterministic financial guardrails (`check_budget_constraint_tool` enforcing a ₹5,00,000 cycle cap and `evaluate_hitl_policy_tool` gating POs `> ₹1,00,000` via LangGraph `interrupt_before` breakpoints) with live checkpoint resumption and deferred-budget re-allocation APIs.
- **Built Resilient Dual-Mode Agent Execution & Full-Stack Command Center:** Integrated Google Gemini and OpenAI LangChain tool-calling with an automatic deterministic mock-LLM fallback for zero-downtime reliability, paired with a FastAPI + React (Vite/Tailwind) dashboard featuring real-time execution traces, CSV/JSON ingestion, and end-to-end `pytest` coverage.
