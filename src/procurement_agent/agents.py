"""Deterministic sourcing, pricing, credit and replenishment workflow."""
from __future__ import annotations
import math, os
from datetime import date, timedelta
from . import tools
from .models import InventoryItem, PurchaseProposal, Supplier, SupplierEvaluation

APPROVAL_THRESHOLD=float(os.getenv("APPROVAL_THRESHOLD","0"))

def sourcing_agent(item: str,suppliers: list[Supplier]) -> list[Supplier]:
    return [s for s in suppliers if s.item.strip().casefold()==item.strip().casefold()]

def price_agent(candidates: list[Supplier], qty: int) -> list[SupplierEvaluation]:
    """Return comparable supplier quotes for a requested quantity."""
    evaluations=[]
    for supplier in candidates:
        quote_qty=max(qty,supplier.moq)
        landed=tools.landed_unit_cost(supplier,quote_qty)
        evaluations.append(SupplierEvaluation(
            supplier=supplier,
            landed_unit_cost=round(landed,4),
            effective_unit_cost=round(tools.effective_unit_cost(supplier,quote_qty),4),
        ))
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

def _evaluate_supplier(inv: InventoryItem,s: Supplier,today: date) -> tuple[SupplierEvaluation,int,date,float,float,float,bool]|None:
    qty,order_date,rop,ss,economic,now=planner_agent(inv,s,today)
    final_qty=qty
    # Recalculate credit capacity after each quantity/discount change. This prevents a
    # volume discount at the planned quantity from overstating the credit-supported quantity.
    for _ in range(5):
        if final_qty<s.moq: return None
        landed=tools.landed_unit_cost(s,final_qty)
        cap=tools.credit_capacity(s,landed)
        if cap<s.moq: return None
        revised=min(qty,cap)
        if revised==final_qty: break
        final_qty=revised
    if final_qty<s.moq: return None
    landed=tools.landed_unit_cost(s,final_qty)
    eligible,cap,notes=tools.credit_check(s,final_qty,landed)
    if not eligible or cap<final_qty:
        return None
    if final_qty<qty:
        notes.append(f"Order quantity reduced from {qty} to {final_qty} by the final credit-capacity check.")
    evaluation=SupplierEvaluation(
        supplier=s,landed_unit_cost=round(landed,4),
        effective_unit_cost=round(tools.effective_unit_cost(s,final_qty),4),
        credit_ok=True,max_qty=cap,credit_notes=notes)
    return evaluation,final_qty,order_date,rop,ss,economic,now

def supervisor(inv: InventoryItem,suppliers: list[Supplier],today: date|None=None,approval_threshold: float|None=None) -> PurchaseProposal:
    today=today or date.today()
    threshold=APPROVAL_THRESHOLD if approval_threshold is None else approval_threshold
    if not math.isfinite(threshold) or threshold<0: raise ValueError("Approval threshold must be finite and non-negative.")
    position=inv.on_hand+inv.on_order
    candidates=sourcing_agent(inv.item,suppliers)
    if not candidates:
        return PurchaseProposal(inv.item,"no_supplier",inventory_position=position,reasons=["No supplier matched the inventory item code."])
    if inv.daily_demand<=0 or inv.order_cost<=0 or inv.holding_cost_per_unit_year<=0:
        return PurchaseProposal(inv.item,"insufficient_data",inventory_position=position,reasons=["Positive daily demand, ordering cost and annual holding cost are required for EOQ planning."])
    evaluated=[]
    for supplier in candidates:
        try: result=_evaluate_supplier(inv,supplier,today)
        except ValueError as exc:
            return PurchaseProposal(inv.item,"insufficient_data",inventory_position=position,reasons=[str(exc)])
        if result is not None: evaluated.append(result)
    if not evaluated:
        return PurchaseProposal(inv.item,"no_supplier",inventory_position=position,reasons=["No matching supplier can satisfy the minimum financial rating and MOQ within the credit limit."])
    evaluations=[row[0] for row in evaluated]
    tools.score_suppliers(evaluations)
    ranking=[]
    for e in sorted(evaluations,key=lambda x:x.score,reverse=True):
        ranking.append({
            "supplier_id":e.supplier.supplier_id,"supplier":e.supplier.name,
            "landed_unit_cost":e.landed_unit_cost,"effective_unit_cost":e.effective_unit_cost,
            "score":e.score,"lead_time_days":e.supplier.lead_time_days,
            "eligible":True,"max_credit_qty":e.max_qty,"notes":e.credit_notes})
    best=max(evaluated,key=lambda row:row[0].score)
    e,qty,order_date,rop,ss,economic,now=best
    total=round(qty*e.landed_unit_cost,2)
    approval=[]
    if total>threshold: approval.append(f"Order value {total:,.2f} exceeds configured threshold {threshold:,.2f}.")
    if qty<max(math.ceil(economic),e.supplier.moq):
        approval.append("Quantity is below EOQ because of the credit limit; review the resulting stockout risk.")
    approval.append("Human approval is mandatory. This agent never places an order or makes a payment.")
    reasons=[
        f"Weighted supplier score: {e.score:.4f}.",
        f"EOQ: {economic:.1f}; reorder point: {rop:.1f}; safety stock: {ss:.1f}.",
        f"Inventory position (on-hand + on-order): {position:.1f}.",
        f"Financing value uses configured annual cost of capital {tools.ANNUAL_COST_OF_CAPITAL:.2%}; late fees are not estimated.",
    ]+e.credit_notes
    return PurchaseProposal(
        item=inv.item,action="order_now" if now else "order_later",
        supplier_name=e.supplier.name,quantity=qty,order_date=order_date.isoformat(),
        unit_cost=e.landed_unit_cost,total_cost=total,payment_terms_days=e.supplier.payment_terms_days,
        reorder_point=round(rop,2),safety_stock=round(ss,2),eoq_quantity=round(economic,2),
        inventory_position=round(position,2),needs_approval=True,approval_reason=" ".join(approval),
        ranking=ranking,reasons=reasons)
