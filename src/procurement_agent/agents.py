"""Deterministic sourcing, pricing, credit and replenishment workflow."""
from __future__ import annotations
import math, os
from datetime import date, timedelta
from . import tools
from .models import InventoryItem, PurchaseProposal, Supplier, SupplierEvaluation
APPROVAL_THRESHOLD=float(os.getenv("APPROVAL_THRESHOLD","0"))

def sourcing_agent(item: str, suppliers: list[Supplier]) -> list[Supplier]:
    return [s for s in suppliers if s.item.strip().casefold()==item.strip().casefold()]

def price_agent(candidates: list[Supplier], qty: int) -> list[SupplierEvaluation]:
    result=[]
    for s in candidates:
        q=max(qty,s.moq); landed=tools.landed_unit_cost(s,q)
        result.append(SupplierEvaluation(s,round(landed,4),round(tools.effective_unit_cost(s,q),4)))
    return result

def credit_agent(evaluations: list[SupplierEvaluation], qty: int) -> list[SupplierEvaluation]:
    for e in evaluations:
        e.credit_ok,e.max_qty,e.credit_notes=tools.credit_check(e.supplier,max(qty,e.supplier.moq),e.landed_unit_cost)
    return evaluations

def planner_agent(inv: InventoryItem,s: Supplier,today: date) -> tuple[int,date,float,float,float,bool]:
    if inv.daily_demand<=0: raise ValueError("Daily demand must be greater than zero to plan a reorder date.")
    ss=tools.safety_stock(inv.demand_std,s.lead_time_days)
    rop=tools.reorder_point(inv.daily_demand,s.lead_time_days,ss)
    position=inv.on_hand+inv.on_order
    economic=tools.eoq(inv.daily_demand,inv.order_cost,inv.holding_cost_per_unit_year)
    if economic<=0: raise ValueError("EOQ unavailable: positive demand, ordering cost and holding cost are required.")
    qty=max(math.ceil(economic),math.ceil(rop+economic-position),s.moq)
    if position<=rop: order_date,now=today,True
    else: order_date,now=today+timedelta(days=math.ceil((position-rop)/inv.daily_demand)),False
    return qty,order_date,rop,ss,economic,now

def supervisor(inv: InventoryItem,suppliers: list[Supplier],today: date|None=None,approval_threshold: float|None=None) -> PurchaseProposal:
    today=today or date.today(); threshold=APPROVAL_THRESHOLD if approval_threshold is None else approval_threshold
    if not math.isfinite(threshold) or threshold<0: raise ValueError("Approval threshold must be finite and non-negative.")
    position=inv.on_hand+inv.on_order; candidates=sourcing_agent(inv.item,suppliers)
    if not candidates: return PurchaseProposal(inv.item,"no_supplier",inventory_position=position,reasons=["No supplier matched the inventory item code."])
    if inv.daily_demand<=0 or inv.order_cost<=0 or inv.holding_cost_per_unit_year<=0:
        return PurchaseProposal(inv.item,"insufficient_data",inventory_position=position,reasons=["Positive daily demand, ordering cost and annual holding cost are required for EOQ planning."])
    provisional=max(1,math.ceil(tools.eoq(inv.daily_demand,inv.order_cost,inv.holding_cost_per_unit_year)))
    evaluations=credit_agent(price_agent(candidates,provisional),provisional)
    eligible=[e for e in evaluations if e.credit_ok]
    if eligible: tools.score_suppliers(eligible,provisional)
    ranking=[]
    for e in sorted(eligible,key=lambda x:x.score,reverse=True):
        ranking.append({"supplier_id":e.supplier.supplier_id,"supplier":e.supplier.name,"landed_unit_cost":e.landed_unit_cost,"effective_unit_cost":e.effective_unit_cost,"score":e.score,"lead_time_days":e.supplier.lead_time_days,"eligible":True,"max_credit_qty":e.max_qty,"notes":e.credit_notes})
    for e in evaluations:
        if not e.credit_ok: ranking.append({"supplier_id":e.supplier.supplier_id,"supplier":e.supplier.name,"landed_unit_cost":e.landed_unit_cost,"effective_unit_cost":e.effective_unit_cost,"score":None,"lead_time_days":e.supplier.lead_time_days,"eligible":False,"max_credit_qty":e.max_qty,"notes":e.credit_notes})
    if not eligible: return PurchaseProposal(inv.item,"no_supplier",inventory_position=position,ranking=ranking,reasons=["All matching suppliers failed financial-rating or MOQ credit checks."])
    feasible=[]
    for e in eligible:
        s=e.supplier
        try: qty,order_date,rop,ss,economic,now=planner_agent(inv,s,today)
        except ValueError as exc: return PurchaseProposal(inv.item,"insufficient_data",inventory_position=position,ranking=ranking,reasons=[str(exc)])
        final_qty=min(qty,e.max_qty)
        if final_qty<s.moq: continue
        landed=tools.landed_unit_cost(s,final_qty); effective=tools.effective_unit_cost(s,final_qty)
        feasible.append((e,final_qty,order_date,rop,ss,economic,now,landed,effective,qty>e.max_qty))
    if not feasible: return PurchaseProposal(inv.item,"no_supplier",inventory_position=position,ranking=ranking,reasons=["No supplier can meet its MOQ within the available credit limit."])
    for row in feasible: row[0].landed_unit_cost,row[0].effective_unit_cost=row[7],row[8]
    tools.score_suppliers([row[0] for row in feasible],provisional)
    best=max(feasible,key=lambda row:row[0].score)
    e,qty,order_date,rop,ss,economic,now,landed,effective,capped=best
    total=round(qty*landed,2); approval=[f"Order value {total:,.2f} vs configured threshold {threshold:,.2f}."] if total>threshold else []
    if capped: approval.append("Quantity reduced to fit supplier credit limit; service-level impact needs review.")
    approval.append("Human approval is mandatory. This agent never places an order or makes a payment.")
    reasons=[f"Weighted supplier score: {e.score:.4f}.",f"EOQ: {economic:.1f}; reorder point: {rop:.1f}; safety stock: {ss:.1f}.",f"Inventory position (on-hand + on-order): {position:.1f}.",f"Financing value uses configured annual cost of capital {tools.ANNUAL_COST_OF_CAPITAL:.2%}; late fees are not estimated."]+e.credit_notes
    return PurchaseProposal(inv.item,"order_now" if now else "order_later",e.supplier.name,qty,order_date.isoformat(),round(landed,4),total,e.supplier.payment_terms_days,round(rop,2),round(ss,2),round(economic,2),round(position,2),True," ".join(approval),ranking,reasons)
