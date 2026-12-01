"""MEVERD v1.0 manager-report adapter for procurement proposals."""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def _portable_source_path(path: Path) -> str:
    """Avoid leaking runner/local absolute paths into portable manager artifacts."""
    return Path(os.path.relpath(path.resolve(), REPOSITORY_ROOT)).as_posix()


def build_manager_report(proposals: list, data_dir: str | Path, demo: bool = False) -> dict:
    """Wrap the complete domain payload in the shared MEVERD v1.0 envelope.

    'complete' describes input/proposal coverage, not external verification.
    All proposed purchases remain approval-gated regardless of value or timing.
    """
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    data_path = Path(data_dir)
    supplier_source = _portable_source_path(data_path / "suppliers.csv")
    inventory_source = _portable_source_path(data_path / "inventory.csv")
    source_files = [
        {"path": supplier_source, "record_type": "supplier_input", "synthetic": bool(demo)},
        {"path": inventory_source, "record_type": "inventory_input", "synthetic": bool(demo)},
    ]
    items = [vars(p).copy() for p in proposals]
    for item in items:
        item["threshold_escalation_required"] = bool(item.get("needs_approval", False))
        item["human_approval_required"] = item.get("action") in {"order_now", "order_later"}
    purchase_proposals = [p for p in proposals if p.action in {"order_now", "order_later"}]
    approval_actions = [
        f"Human approval required before any purchase: {p.action} {p.quantity} units of "
        f"{p.item} from {p.supplier_name or 'no supplier'}; estimated total {p.total_cost:.2f}."
        for p in purchase_proposals
    ]
    total = round(sum(float(p.total_cost) for p in proposals), 2)
    immediate = sum(1 for p in proposals if p.action == "order_now")
    no_supplier = sum(1 for p in proposals if p.action == "no_supplier")
    threshold_escalations = sum(1 for p in proposals if p.needs_approval)
    warnings = [
        "Supplier quotes, inventory balances, demand, credit limits and costs have not been independently verified.",
        "Currency and physical units are not declared by the source CSV schema; numeric totals are therefore reported in unspecified input units.",
        "A proposal is not a purchase order. No supplier contact, order, payment or contractual commitment was executed.",
        "Every purchase proposal requires explicit human authorization before execution, irrespective of its value or planned date.",
    ]
    if demo:
        warnings.insert(0, "DEMO ONLY: all input records are synthetic and must not be used for real purchasing.")
    recommendations = []
    for p in proposals:
        recommendations.append({
            "recommendation_id": f"procurement-{p.item}",
            "action": f"{p.action}: {p.quantity} units of {p.item}",
            "action_type": "purchase_proposal",
            "rationale": "; ".join(p.reasons),
            "priority": "high" if p.action == "order_now" else "medium",
            "approval_required": p.action in {"order_now", "order_later"},
            "evidence_refs": [supplier_source, inventory_source],
        })
    risks = [
        {"risk_id": "PROC-DATA-UNVERIFIED", "category": "data_quality", "severity": "high",
         "title": "Supplier and inventory inputs are unverified",
         "description": "Do not use the report for a live purchase until input provenance, freshness, units and currency are validated.",
         "evidence_refs": [supplier_source, inventory_source]},
    ]
    if no_supplier:
        risks.append(
            {"risk_id": "PROC-NO-SUPPLIER", "category": "supply", "severity": "high",
             "title": "Items without an eligible supplier",
             "description": f"{no_supplier} proposal line(s) have no eligible supplier.",
             "evidence_refs": [supplier_source, inventory_source]}
        )
    return {
        "schema_version": "1.0",
        "demo_mode": bool(demo),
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
            {"name": "Proposals requiring threshold escalation", "value": threshold_escalations, "unit": "lines", "period": "current_run"},
            {"name": "Purchase proposals requiring human authorization", "value": len(purchase_proposals), "unit": "lines", "period": "current_run"},
        ],
        "risks": risks,
        "recommendations": recommendations,
        "assumptions": [
            "The calculations use the values and units exactly as supplied in the two CSV files.",
            "The model's configured service level, capital cost and scoring weights are assumptions, not empirically calibrated values.",
        ],
        "unknowns": [
            "Currency, product unit/pack size, tax treatment and quote validity are not represented in the input schema.",
            "Actual demand forecast quality, supplier performance history and available cash are not verified by this run.",
        ],
        "evidence_references": [supplier_source, inventory_source],
        "claims": [
            {"topic": "proposed_purchase_total", "value": total,
             "unit": "unspecified_input_currency_units", "period": "current_run",
             "evidence_reference": supplier_source},
        ],
        "data_quality": {
            "overall_status": "unverified",
            "warnings": warnings,
            "coverage": {"inventory_items": len(proposals), "items_without_supplier": no_supplier},
            "sources": source_files,
        },
        "summary": {
            "proposal_lines": len(proposals),
            "immediate_proposals": immediate,
            "approval_queue_count": len(approval_actions),
            "threshold_escalation_count": threshold_escalations,
            "proposed_total_unspecified_units": total,
            "demo": bool(demo),
            "live_execution": False,
            "approval_semantics": "needs_approval/threshold_escalation_required means policy-threshold escalation; human_approval_required is true for every purchase proposal.",
        },
        "status": "conditional",
        "approval_required_actions": approval_actions,
        "actions_requiring_approval": approval_actions,
        "execution_performed": False,
        "analysis_performed": True,
        "source_report_ids": [],
        "payload": {"items": items},
    }
