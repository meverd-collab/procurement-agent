from datetime import date
from pathlib import Path
import pytest
from procurement_agent import tools
from procurement_agent.agents import supervisor
from procurement_agent.models import InventoryItem
ROOT=Path(__file__).resolve().parents[1]
@pytest.fixture
def suppliers(): return tools.load_suppliers(ROOT/"suppliers.csv")
@pytest.fixture
def steel_inventory(): return next(i for i in tools.load_inventory(ROOT/"inventory.csv") if i.item=="steel_sheet")
def test_eoq_known_value(): assert tools.eoq(100,100,2)==pytest.approx(1910.4973,rel=1e-5)
def test_volume_discount_applies(suppliers):
 s=suppliers[0]; assert tools.landed_unit_cost(s,s.discount_min_qty)<tools.landed_unit_cost(s,1)
def test_invalid_discount_rejected(tmp_path):
 path=tmp_path/"suppliers.csv"
 path.write_text("supplier_id,name,item,unit_price,volume_discount_pct,discount_min_qty,shipping_per_unit,lead_time_days,payment_terms_days,credit_limit,financial_rating,quality,on_time_rate,late_fee_pct,moq\nS1,A,item,10,120,10,0,1,0,1000,0.8,0.8,0.8,0,1\n",encoding="utf-8")
 with pytest.raises(ValueError,match="volume_discount_pct"): tools.load_suppliers(path)
def test_credit_capacity_uses_landed_cost(suppliers):
 s=suppliers[0]; assert tools.credit_capacity(s,tools.landed_unit_cost(s,1))==int(s.credit_limit//tools.landed_unit_cost(s,1))
def test_low_rating_supplier_rejected(suppliers):
 s=next(v for v in suppliers if v.name=="ShadyTrade"); assert not tools.credit_check(s,100,tools.landed_unit_cost(s,100))[0]
def test_supplier_score_independent_of_candidate_list(suppliers):
 from procurement_agent.agents import price_agent
 candidate=next(v for v in suppliers if v.name=="Alpha Steel")
 alone=price_agent([candidate],400); tools.score_suppliers(alone)
 group=price_agent(suppliers,400); eligible=[v for v in group if v.supplier.financial_rating>=0.5]; tools.score_suppliers(eligible)
 assert alone[0].score==next(v.score for v in eligible if v.supplier.name==candidate.name)
def test_supervisor_always_requires_human_approval(suppliers,steel_inventory):
 p=supervisor(steel_inventory,suppliers,date(2026,1,1)); assert p.action=="order_now" and p.quantity>0 and p.needs_approval
 assert "Human approval is mandatory" in p.approval_reason
def test_well_stocked_item_orders_later(suppliers):
 inv=next(v for v in tools.load_inventory(ROOT/"inventory.csv") if v.item=="bolt_m8")
 p=supervisor(inv,suppliers,date(2026,1,1)); assert p.action=="order_later" and p.order_date>"2026-01-01"
def test_no_supplier_means_no_order(steel_inventory):
 p=supervisor(steel_inventory,[],date(2026,1,1)); assert p.action=="no_supplier" and p.quantity==0
def test_zero_demand_returns_insufficient_data(suppliers):
 inv=InventoryItem("steel_sheet",10,0,0,0,100,10)
 assert supervisor(inv,suppliers,date(2026,1,1)).action=="insufficient_data"
def test_late_fee_is_not_assumed_certain(suppliers):
 s=next(v for v in suppliers if v.name=="Alpha Steel"); notes=tools.credit_check(s,100,tools.landed_unit_cost(s,100))[2]
 assert any("not priced" in n for n in notes)

def test_price_agent_is_available(suppliers):
 from procurement_agent.agents import price_agent
 quotes=price_agent(suppliers,500)
 assert len(quotes)==len(suppliers)
 assert all(q.landed_unit_cost>0 for q in quotes)
