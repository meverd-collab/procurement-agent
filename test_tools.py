import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from procurement_agent import agents, tools  # noqa: E402

# CSV fixtures currently live in the repository root.
DATA = ROOT


def test_eoq_known_value():
    # annual=36500, S=100, H=2 -> sqrt(2*36500*100/2)=1910.5
    assert abs(tools.eoq(100, 100, 2) - 1910.5) < 0.1


def test_volume_discount_applies():
    supplier = tools.load_suppliers(DATA / "suppliers.csv")[0]
    assert tools.landed_unit_cost(
        supplier, supplier.discount_min_qty
    ) < tools.landed_unit_cost(supplier, 1)


def test_low_rating_supplier_rejected():
    shady = [
        supplier
        for supplier in tools.load_suppliers(DATA / "suppliers.csv")
        if supplier.name == "ShadyTrade"
    ][0]
    eligible, _, _ = tools.credit_check(shady, 100, 50.0)
    assert not eligible


def test_supervisor_orders_steel_now():
    suppliers = tools.load_suppliers(DATA / "suppliers.csv")
    inventory = [
        item for item in tools.load_inventory(DATA / "inventory.csv")
        if item.item == "steel_sheet"
    ][0]
    proposal = agents.supervisor(inventory, suppliers, date(2026, 1, 1))
    assert proposal.action == "order_now"
    assert proposal.quantity > 0
    assert proposal.supplier_name != "ShadyTrade"


def test_well_stocked_item_orders_later():
    suppliers = tools.load_suppliers(DATA / "suppliers.csv")
    inventory = [
        item for item in tools.load_inventory(DATA / "inventory.csv")
        if item.item == "bolt_m8"
    ][0]
    proposal = agents.supervisor(inventory, suppliers, date(2026, 1, 1))
    assert proposal.action == "order_later"
    assert proposal.order_date > "2026-01-01"
