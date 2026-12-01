"""MEVERD v1.0 manager-report adapter for procurement proposals."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def build_manager_report(proposals: list, data_dir: str | Path, demo: bool = False) -> dict:
    """Wrap the complete domain payload in the shared MEVERD v1.0 envelope.

    'complete' describes whether this run produced a full proposal for each input
    inventory row; data_quality remains unverified for unvalidated source data.
    """
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    data_path = Path(data_dir)
    items = [vars(p).copy() for p in proposals]
    approval_actions = [
        f"Review purchase proposal for {p.item}: {p.quantity} units from "
        f"{p.supplier_name or 'no supplier'}; estimated total {p.total_cost:.2f}."
        for p in proposals if p.needs_approval
    ]
    total = round(sum(float(p.total_cost) for p in proposals), 2)
    immediate = sum(1 for p in proposals if p.action == "order_now")
    no_supplier = sum(1 for p in proposals if p.action == "no_supplier")
    missing = sum(1 for p in proposals if p.action == "no_supplier")
    warnings = [
        "Supplier quotes, inventory balances, demand, credit limits and costs have not been independently verified.",
        "Currency and physical units are not declared by the source CSV schema; numeric totals are therefore reported in unspecified input units.",
        "A proposal is not a purchase order. No supplier contact, order, payment or contractual commitment was executed.",
    ]
    if demo:
        warnings.insert(0, "DEMO ONLY: all input records are synthetic and must not be used for real purchasing.")
    source_files = [
        {"path": str(data_path / "suppliers.csv"), "record_type": "supplier_input",
         "synthetic": bool(demo)},
        {"path": str(data_path / "inventory.csv"), "record_type": "inventory_input",
         "synthetic": bool(demo)},
    ]
    recommendations = []
    for p in proposals:
        recommendations.append({
            "recommendation_id": f"procurement-{p.item}",
            "action": f"{p.action}: {p.quantity} units of {p.item}",
            "action_type": "purchase_proposal",
            "rationale": "; ".join(p.reasons),
            "priority": "high" if p.action == "order_now" else "medium",
            "approval_required": bool(p.needs_approval),
            "evidence_refs": [str(data_path / "suppliers.csv"), str(data_path / "inventory.csv")],
        })
    return {
        "schema_version": "1.0",
        "report_id": f"procurement-{uuid4()}",
        "manager_id": "procurement",
        "agent_version": "1.0",
        "generated_at": now,
        "data_status": "complete" if proposals and not no_supplier else "partial",
        "tasks": [],
        "kpis": [
            {"name": "Proposed purchase lines", "value": len(proposals), "unit": "lines", "period": "current_run"},
            {"name": "Immediate purchase proposals", "value": immediate, "unit": "lines", "period": "current_run"},
            {"name": "Proposed total", "value": total, "unit": "unspecified_input_currency_units", "period": "current_run"},
            {"name": "Approval-required proposals", "value": len(approval_actions), "unit": "lines", "period": "current_run"},
        ],
        "risks": [
            {"risk_id": "PROC-DATA-UNVERIFIED", "category": "data_quality", "severity": "high",
             "title": "Supplier and inventory inputs are unverified",
             "description": "Do not use the report for a live purchase until input provenance, freshness, units and currency are validated.",
             "evidence_refs": [s["path"] for s in source_files]},
            {"risk_id": "PROC-NO-SUPPLIER", "category": "supply", "severity": "high",
             "title": "Items without an eligible supplier",
             "description": f"{no_supplier} proposal line(s) have no eligible supplier.",
             "evidence_refs": [s["path"] for s in source_files]},
        ],
        "recommendations": recommendations,
        "assumptions": [
            "The calculations use the values and units exactly as supplied in the two CSV files.",
            "The model's configured service level, capital cost and scoring weights are assumptions, not empirically calibrated values.",
        ],
        "unknowns": [
            "Currency, product unit/pack size, tax treatment and quote validity are not represented in the input schema.",
            "Actual demand forecast quality, supplier performance history and available cash are not verified by this run.",
        ],
        "evidence_references": [s["path"] for s in source_files],
        "claims": [
            {"topic": "proposed_purchase_total", "value": total,
             "unit": "unspecified_input_currency_units", "period": "current_run",
             "evidence_reference": str(data_path / "suppliers.csv")},
        ],
        "data_quality": {
            "overall_status": "unverified",
            "warnings": warnings,
            "coverage": {"inventory_items": len(proposals), "items_without_supplier": missing},
            "sources": source_files,
        },
        "summary": {
            "proposal_lines": len(proposals),
            "immediate_proposals": immediate,
            "approval_queue_count": len(approval_actions),
            "proposed_total_unspecified_units": total,
            "demo": bool(demo),
            "live_execution": False,
        },
        "status": "conditional",
        "approval_required_actions": approval_actions,
        "actions_requiring_approval": approval_actions,
        "execution_performed": False,
        "analysis_performed": True,
        "source_report_ids": [],
        "payload": {"items": items},
    }
