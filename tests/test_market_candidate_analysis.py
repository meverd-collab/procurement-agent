"""Procurement's mission-scoped candidate-register consumption tests."""
import importlib.util
from pathlib import Path
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "meverd_specialist_analysis.py"
SPEC = importlib.util.spec_from_file_location("procurement_specialist_analysis", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def register_fixture():
    return {
        "schema_version": "meverd.market-candidate-register.v1",
        "compact_encoding": "arrays-v1",
        "mission_id": "MISSION-0037",
        "summary": {
            "candidate_count": 1,
            "product_evidence_count": 1,
            "seller_offer_observation_count": 2,
            "numeric_source_unit_price_count": 1,
            "price_comparison_eligible_count": 0,
            "verified_evidence_count": 0,
            "confirmed_demand_count": 0,
            "sku_matches_confirmed": 0,
        },
        "candidates": [{
            "candidate_id": "CAND-01",
            "mission_id": "MISSION-0037",
            "source_id": "torob",
            "source_product_id": "p-1",
            "raw_product_title": "چسب پهن ۵ سانتی",
            "sku_match_confirmed": False,
            "demand_status": "not_assessed",
            "verified": False,
            "product_evidence_refs": [["product-1", "https://torob.com/p/p-1/", "2026-12-06T00:00:00Z"]],
            "offer_source_url": "https://api.torob.com/sellers/?prk=p-1",
            "offer_captured_at_utc": "2026-12-06T00:00:00Z",
            "price_observations": [
                ["offer-1", "123000", "str", 123000, None, "unknown_needs_manual_confirmation",
                 None, "unknown_needs_manual_confirmation", False, False, "observed", False, False, False],
                ["offer-2", None, "none", None, None, "unknown_needs_manual_confirmation",
                 None, "unknown_needs_manual_confirmation", True, False, "observed", False, False, False],
            ],
        }],
    }


def test_procurement_consumes_full_mission_candidate_and_offer_lineage_without_promoting_evidence():
    result = MODULE.analyse_market_candidate_register(register_fixture(), "MISSION-0037")
    assert result["summary"]["candidate_count"] == 1
    assert result["summary"]["seller_offer_observation_count"] == 2
    candidate = result["candidates"][0]
    assert candidate["candidate_id"] == "CAND-01"
    assert candidate["product_evidence_refs"][0]["evidence_id"] == "product-1"
    assert [item["evidence_id"] for item in candidate["seller_offer_observations"]] == ["offer-1", "offer-2"]
    assert candidate["seller_offer_observations"][0]["numeric_value_source_units"] == 123000
    assert candidate["seller_offer_observations"][0]["currency"] is None
    assert candidate["seller_offer_observations"][0]["sale_unit"] is None
    assert candidate["seller_offer_observations"][0]["verified"] is False
    assert candidate["seller_offer_observations"][0]["price_comparison_allowed"] is False


def test_procurement_report_attaches_candidate_analysis_and_keeps_quotes_at_zero():
    source = {
        "mission_id": "MISSION-0037",
        "manager_id": "procurement",
        "demo_mode": False,
        "findings": {"supplier_candidates": 0, "formal_supplier_quotes": 0},
        "missing_inputs": ["formal_supplier_quotes"],
        "evidence": [],
        "market_candidate_register": register_fixture(),
    }
    report = MODULE.analyse("procurement", source)
    analysis = report["findings"]["market_candidate_analysis"]
    assert analysis["summary"]["candidate_count"] == 1
    assert report["findings"]["formal_quotes_received"] == 0
    assert report["unit_economics_inputs"] == []
    assert report["execution_performed"] is False
    assert report["external_actions_performed"] is False
    assert "formal supplier quotes" in analysis["interpretation"]


def test_procurement_rejects_cross_mission_candidate_register():
    register = register_fixture()
    register["mission_id"] = "MISSION-0036"
    with pytest.raises(ValueError, match="mission_id mismatch"):
        MODULE.analyse_market_candidate_register(register, "MISSION-0037")


def test_procurement_rejects_invalid_or_duplicate_evidence_ids():
    register = register_fixture()
    register["candidates"][0]["price_observations"][1][0] = "product-1"
    with pytest.raises(ValueError, match="duplicate offer evidence ID"):
        MODULE.analyse_market_candidate_register(register, "MISSION-0037")


def test_procurement_rejects_non_finite_source_unit_prices():
    for value in (float("nan"), float("inf"), float("-inf"), True):
        register = register_fixture()
        register["candidates"][0]["price_observations"][0][3] = value
        with pytest.raises(ValueError, match="must be finite or null"):
            MODULE.analyse_market_candidate_register(register, "MISSION-0037")


def test_procurement_rejects_false_price_comparison_eligibility():
    register = register_fixture()
    register["candidates"][0]["price_observations"][0][12] = True
    register["summary"]["price_comparison_eligible_count"] = 1
    with pytest.raises(ValueError, match="comparison-eligible without confirmed price basis"):
        MODULE.analyse_market_candidate_register(register, "MISSION-0037")


def test_missing_candidate_register_is_reported_as_missing_input():
    source = {
        "mission_id": "MISSION-0037",
        "manager_id": "procurement",
        "demo_mode": False,
        "findings": {},
        "missing_inputs": [],
        "evidence": [],
    }
    report = MODULE.analyse("procurement", source)
    assert "mission_scoped_market_candidate_register" in report["missing_inputs"]
    assert report["findings"]["market_candidate_analysis"] is None
