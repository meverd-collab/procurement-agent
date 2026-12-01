from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from procurement_agent import agents, tools


DATA = ROOT / "data" / "demo"


def test_demo_fixture_is_synthetic_and_complete():
    suppliers = tools.load_suppliers(DATA / "suppliers.csv")
    inventory = tools.load_inventory(DATA / "inventory.csv")
    assert len(suppliers) == 3
    assert {s.item for s in suppliers} == {"packaging_tape", "trash_bags"}
    assert {i.item for i in inventory} == {"packaging_tape", "trash_bags"}


def test_packaging_tape_generates_approval_gated_order():
    suppliers = tools.load_suppliers(DATA / "suppliers.csv")
    item = next(i for i in tools.load_inventory(DATA / "inventory.csv") if i.item == "packaging_tape")
    proposal = agents.supervisor(item, suppliers, date(2026, 12, 1))
    assert proposal.action == "order_now"
    assert proposal.quantity > 0
    assert proposal.total_cost > 25_000
    assert proposal.needs_approval is True
    assert proposal.supplier_name in {"Demo Supplier Alpha", "Demo Supplier Beta"}


def test_well_stocked_trash_bags_are_scheduled_later():
    suppliers = tools.load_suppliers(DATA / "suppliers.csv")
    item = next(i for i in tools.load_inventory(DATA / "inventory.csv") if i.item == "trash_bags")
    proposal = agents.supervisor(item, suppliers, date(2026, 12, 1))
    assert proposal.action == "order_later"
    assert proposal.order_date > "2026-12-01"
    assert proposal.needs_approval is False


def test_unknown_item_never_creates_purchase():
    item = next(i for i in tools.load_inventory(DATA / "inventory.csv") if i.item == "packaging_tape")
    proposal = agents.supervisor(item, [], date(2026, 12, 1))
    assert proposal.action == "no_supplier"
    assert proposal.quantity == 0
    assert proposal.total_cost == 0
