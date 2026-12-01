import json
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from procurement_agent.manager_report import build_manager_report
from jsonschema import Draft202012Validator, FormatChecker
from procurement_agent import agents, tools


def test_manager_report_matches_v1_required_envelope_and_preserves_payload():
    data = ROOT / "data" / "demo"
    suppliers = tools.load_suppliers(data / "suppliers.csv")
    inventory = tools.load_inventory(data / "inventory.csv")
    proposals = [agents.supervisor(item, suppliers, datetime(2026, 12, 1).date()) for item in inventory]
    report = build_manager_report(proposals, data, demo=True)

    schema = json.loads((ROOT / "schemas" / "manager-report.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(report)
    required = {"schema_version", "report_id", "manager_id", "generated_at", "data_status"}
    assert required.issubset(report)
    assert report["schema_version"] == "1.0"
    assert report["manager_id"] == "procurement"
    assert report["data_status"] in {"complete", "partial", "insufficient_data"}
    datetime.fromisoformat(report["generated_at"].replace("Z", "+00:00"))
    assert report["payload"]["items"] and len(report["payload"]["items"]) == len(proposals)
    assert report["summary"]["demo"] is True
    assert report["execution_performed"] is False
    assert report["analysis_performed"] is True
    assert report["data_quality"]["overall_status"] == "unverified"
    assert report["data_quality"]["warnings"]
    assert report["approval_required_actions"] == report["actions_requiring_approval"]
    assert len(report["approval_required_actions"]) == 2\n    assert all(r["approval_required"] for r in report["recommendations"])\n    assert report["summary"]["threshold_escalation_count"] == 1\n    assert all(not Path(s["path"]).is_absolute() for s in report["data_quality"]["sources"])\n    assert len(report["recommendations"]) == len(proposals)


def test_manager_report_marks_missing_supplier_as_partial_and_keeps_unknowns():
    data = ROOT / "data" / "demo"
    inventory = tools.load_inventory(data / "inventory.csv")
    proposals = [agents.supervisor(inventory[0], [], datetime(2026, 12, 1).date())]
    report = build_manager_report(proposals, data, demo=True)
    assert report["data_status"] == "partial"
    assert report["payload"]["items"][0]["action"] == "no_supplier"
    assert report["unknowns"]\n    assert report["risks"] and all(r["risk_id"] != "PROC-NO-SUPPLIER" for r in report["risks"])
