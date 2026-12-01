"""Four specialised agents + a supervisor. Each step is a plain function so it is
easy to test; the supervisor wires them in order (Sourcing -> Price -> Credit -> Planner)."""
from __future__ import annotations
import math
from datetime import date, timedelta

from . import tools
from .models import (InventoryItem, PurchaseProposal, Supplier, SupplierEvaluation)

APPROVAL_THRESHOLD = 25_000.0  # orders above this need a human decision


# 1) Sourcing Agent: who can supply this item?
def sourcing_agent(item: str, suppliers: list[Supplier]) -> list[Supplier]:
    return [s for s in suppliers if s.item == item]


# 2) Price Comparison Agent: total landed cost, volume discount, financing value
def price_agent(cands: list[Supplier], qty: int) -> list[SupplierEvaluation]:
    evals = []
    for s in cands:
        q = max(qty, s.moq)
        evals.append(SupplierEvaluation(
            supplier=s,
            landed_unit_cost=round(tools.landed_unit_cost(s, q), 4),
            effective_unit_cost=round(tools.effective_unit_cost(s, q), 4),
        ))
    return evals


# 3) Credit Agent: credit limit, rating, payment terms
def credit_agent(evals: list[SupplierEvaluation], qty: int) -> list[SupplierEvaluation]:
    for e in evals:
        q = max(qty, e.supplier.moq)
        e.credit_ok, e.max_qty, e.credit_notes = tools.credit_check(e.supplier, q, e.landed_unit_cost)
    return evals


# 4) Order Planner Agent: when and how much
def planner_agent(inv: InventoryItem, supplier: Supplier, today: date) -> tuple[int, date, float, float, bool]:
    ss = tools.safety_stock(inv.demand_std, supplier.lead_time_days)
    rop = tools.reorder_point(inv.daily_demand, supplier.lead_time_days, ss)
    position = inv.on_hand + inv.on_order
    e = tools.eoq(inv.daily_demand, inv.order_cost, inv.holding_cost_per_unit_year)
    target = rop + e  # order-up-to level
    qty = max(math.ceil(target - position), math.ceil(e), supplier.moq)
    if position <= rop:
        order_date, now = today, True
    else:
        days = (position - rop) / inv.daily_demand if inv.daily_demand > 0 else 9999
        order_date, now = today + timedelta(days=int(days)), False
    return qty, order_date, rop, ss, now


def supervisor(inv: InventoryItem, suppliers: list[Supplier], today: date | None = None) -> PurchaseProposal:
    today = today or date.today()
    cands = sourcing_agent(inv.item, suppliers)
    if not cands:
        return PurchaseProposal(item=inv.item, action="no_supplier",
                                reasons=["No supplier found for this item."])

    # provisional quantity from EOQ to compare suppliers fairly
    prov_qty = max(1, math.ceil(tools.eoq(inv.daily_demand, inv.order_cost, inv.holding_cost_per_unit_year)))
    evals = price_agent(cands, prov_qty)
    evals = credit_agent(evals, prov_qty)
    # price every supplier at the quantity it can really supply (credit-capped, >= MOQ)
    for e in evals:
        if e.credit_ok and e.max_qty < prov_qty:
            e.landed_unit_cost = round(tools.landed_unit_cost(e.supplier, e.max_qty), 4)
            e.effective_unit_cost = round(tools.effective_unit_cost(e.supplier, e.max_qty), 4)
    ok = [e for e in evals if e.credit_ok]
    tools.score_suppliers(ok)
    ranking = [{
        "supplier": e.supplier.name, "landed_unit_cost": e.landed_unit_cost,
        "effective_unit_cost": e.effective_unit_cost, "score": e.score,
        "lead_time_days": e.supplier.lead_time_days, "eligible": True,
        "notes": e.credit_notes} for e in sorted(ok, key=lambda x: -x.score)]
    ranking += [{
        "supplier": e.supplier.name, "landed_unit_cost": e.landed_unit_cost,
        "effective_unit_cost": e.effective_unit_cost, "score": None,
        "lead_time_days": e.supplier.lead_time_days, "eligible": False,
        "notes": e.credit_notes} for e in evals if not e.credit_ok]

    if not ok:
        return PurchaseProposal(item=inv.item, action="no_supplier", ranking=ranking,
                                reasons=["All suppliers failed the credit check."])

    best = max(ok, key=lambda e: e.score)
    qty, order_date, rop, ss, now = planner_agent(inv, best.supplier, today)

    # cap the quantity by credit capacity, then re-price with the final quantity
    capped = qty > best.max_qty
    if capped:
        qty = best.max_qty
    final = credit_agent(price_agent([best.supplier], qty), qty)[0]
    total = round(qty * final.landed_unit_cost, 2)
    reasons = [
        f"Best weighted score {best.score:.2f} among {len(ok)} eligible supplier(s).",
        f"Reorder point {rop:.0f} (safety stock {ss:.0f}), inventory position "
        f"{inv.on_hand + inv.on_order:.0f}.",
    ] + final.credit_notes
    if capped:
        reasons.append("Planned quantity was reduced to fit the credit limit; consider a limit "
                       "increase or a second supplier for the remainder.")
    return PurchaseProposal(
        item=inv.item, action="order_now" if now else "order_later",
        supplier_name=best.supplier.name, quantity=qty, order_date=order_date.isoformat(),
        unit_cost=final.landed_unit_cost, total_cost=total,
        payment_terms_days=best.supplier.payment_terms_days,
        reorder_point=round(rop, 1), safety_stock=round(ss, 1),
        needs_approval=total > APPROVAL_THRESHOLD or capped,
        ranking=ranking, reasons=reasons)
