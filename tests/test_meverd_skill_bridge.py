import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "meverd_specialist_analysis.py"
SPEC = importlib.util.spec_from_file_location("meverd_specialist_analysis", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_skill_invocations_are_preserved_for_central_validation():
    invocation = {
        "skill_id": "sku-normalizer",
        "input_mode": "synthetic",
        "payload": {"source_descriptions": [{"source_id": "SYN-1", "original_text": "synthetic tape"}],
                    "attributes": [], "unknowns": ["thickness"], "conflicts": []}
    }
    source = {
        "manager_id": "procurement",
        "mission_id": "MISSION-SYNTHETIC",
        "demo_mode": False,
        "evidence": [],
        "findings": {},
        "missing_inputs": ["formal supplier quotes"],
        "skill_invocations": [invocation],
    }
    report = MODULE.analyse("procurement", source)
    assert report["skill_invocations"] == [invocation]
    assert report["skill_invocation_count"] == 1
    assert report["external_actions_performed"] is False
    assert report["evidence"] == []


def test_invalid_skill_invocation_container_is_rejected():
    source = {
        "manager_id": "procurement",
        "mission_id": "MISSION-SYNTHETIC",
        "demo_mode": False,
        "evidence": [],
        "findings": {},
        "missing_inputs": [],
        "skill_invocations": "not-an-array",
    }
    try:
        MODULE.analyse("procurement", source)
    except ValueError as exc:
        assert "skill_invocations" in str(exc)
    else:
        raise AssertionError("invalid skill invocation container was accepted")
