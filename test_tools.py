import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from procurement_agent import agents, tools  # noqa: E402

DATA = Path(__file__).parent.parent / "data"


def test_eoq_known_value():
    # annual=36500, S=100, H=2 -> sqrt(2*36500*100/2)=1910.4
    assert abs(tools.eoq(100, 100, 2) - 1910.5) < 0.1


def test_volume_discount_applies():
    s = tools.load_suppliers(DATA / "suppliers.csv")[0]
    assert tools.landed_unit_cost(s, s.discount_min_qty) < tools.landed_unit_cost(s, 1)


def test_low_rating_supplier_rejected():
    shady = [s for s in tools.load_suppliers(DATA / "suppliers.csv") if s.name == "ShadyTrade"][0]
    ok, _, _ = tools.credit_check(shady, 100, 50.0)
    assert not ok


def test_supervisor_orders_steel_now():
    sup = tools.load_suppliers(DATA / "suppliers.csv")
    inv = [i for i in tools.load_inventory(DATA / "inventory.csv") if i.item == "steel_sheet"][0]
    p = agents.supervisor(inv, sup, date(2026, 1, 1))
    assert p.action == "order_now" and p.quantity > 0 and p.supplier_name != "ShadyTrade"


def test_well_stocked_item_orders_later():
    sup = tools.load_suppliers(DATA / "suppliers.csv")
    inv = [i for i in tools.load_inventory(DATA / "inventory.csv") if i.item == "bolt_m8"][0]
    p = agents.supervisor(inv, sup, date(2026, 1, 1))
    assert p.action == "order_later" and p.order_date > "2026-01-01"
