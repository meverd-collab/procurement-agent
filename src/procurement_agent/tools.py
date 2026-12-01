"""Deterministic calculations. No LLM here, so results are reproducible."""
from __future__ import annotations
import csv
import math
from pathlib import Path

from .models import InventoryItem, Supplier

Z_SERVICE_LEVEL = 1.65  # ~95% service level
COST_OF_CAPITAL = 0.18  # annual; used to value longer payment terms
MIN_FINANCIAL_RATING = 0.5

WEIGHTS = {"cost": 0.40, "quality": 0.15, "delivery": 0.15, "lead_time": 0.15, "financial": 0.15}


def _read(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_suppliers(path: str | Path) -> list[Supplier]:
    out = []
    for r in _read(path):
        out.append(Supplier(
            supplier_id=r["supplier_id"], name=r["name"], item=r["item"],
            unit_price=float(r["unit_price"]),
            volume_discount_pct=float(r["volume_discount_pct"]),
            discount_min_qty=int(r["discount_min_qty"]),
            shipping_per_unit=float(r["shipping_per_unit"]),
            lead_time_days=int(r["lead_time_days"]),
            payment_terms_days=int(r["payment_terms_days"]),
            credit_limit=float(r["credit_limit"]),
            financial_rating=float(r["financial_rating"]),
            quality=float(r["quality"]), on_time_rate=float(r["on_time_rate"]),
            late_fee_pct=float(r["late_fee_pct"]), moq=int(r["moq"]),
        ))
    return out


def load_inventory(path: str | Path) -> list[InventoryItem]:
    return [InventoryItem(
        item=r["item"], on_hand=float(r["on_hand"]), on_order=float(r["on_order"]),
        daily_demand=float(r["daily_demand"]), demand_std=float(r["demand_std"]),
        order_cost=float(r["order_cost"]),
        holding_cost_per_unit_year=float(r["holding_cost_per_unit_year"]),
    ) for r in _read(path)]


def eoq(daily_demand: float, order_cost: float, holding_cost_year: float) -> float:
    annual = daily_demand * 365
    if annual <= 0 or holding_cost_year <= 0:
        return 0.0
    return math.sqrt(2 * annual * order_cost / holding_cost_year)


def safety_stock(demand_std: float, lead_time_days: float, z: float = Z_SERVICE_LEVEL) -> float:
    return z * demand_std * math.sqrt(max(lead_time_days, 0))


def reorder_point(daily_demand: float, lead_time_days: float, ss: float) -> float:
    return daily_demand * lead_time_days + ss


def landed_unit_cost(s: Supplier, qty: int) -> float:
    price = s.unit_price
    if s.discount_min_qty and qty >= s.discount_min_qty:
        price *= 1 - s.volume_discount_pct / 100
    return price + s.shipping_per_unit


def effective_unit_cost(s: Supplier, qty: int) -> float:
    """Landed cost minus the financing value of the payment terms."""
    landed = landed_unit_cost(s, qty)
    benefit = landed * COST_OF_CAPITAL * s.payment_terms_days / 365
    return landed - benefit


def credit_capacity(s: Supplier, landed_cost: float) -> int:
    """Max units we can buy on this supplier's credit limit."""
    return int(s.credit_limit // landed_cost) if landed_cost > 0 else 0


def credit_check(s: Supplier, qty: int, landed_cost: float) -> tuple[bool, int, list[str]]:
    """Returns (eligible, max_affordable_qty, notes). A supplier is rejected for a poor
    financial rating or if the credit limit cannot even cover its MOQ. Exceeding the limit
    for the planned qty only caps the quantity."""
    ok, notes = True, []
    cap = credit_capacity(s, landed_cost)
    if s.financial_rating < MIN_FINANCIAL_RATING:
        ok = False
        notes.append(f"Low financial rating ({s.financial_rating:.2f} < {MIN_FINANCIAL_RATING})")
    if cap < s.moq:
        ok = False
        notes.append(f"Credit limit {s.credit_limit:,.0f} cannot cover MOQ {s.moq}")
    elif qty > cap:
        notes.append(f"Qty capped by credit limit: max {cap} units (wanted {qty})")
    if s.payment_terms_days == 0:
        notes.append("Prepayment required (no credit terms)")
    else:
        notes.append(f"Net {s.payment_terms_days} days, late fee {s.late_fee_pct}%")
    return ok, cap, notes


def _norm_low_is_good(value: float, values: list[float]) -> float:
    lo, hi = min(values), max(values)
    return 1.0 if hi == lo else (hi - value) / (hi - lo)


def score_suppliers(evals: list) -> None:
    """Min-max normalise cost and lead time, apply weights. Mutates evals[i].score (0..1)."""
    if not evals:
        return
    costs = [e.effective_unit_cost for e in evals]
    leads = [float(e.supplier.lead_time_days) for e in evals]
    for e in evals:
        s = e.supplier
        e.score = round(
            WEIGHTS["cost"] * _norm_low_is_good(e.effective_unit_cost, costs)
            + WEIGHTS["lead_time"] * _norm_low_is_good(s.lead_time_days, leads)
            + WEIGHTS["quality"] * s.quality
            + WEIGHTS["delivery"] * s.on_time_rate
            + WEIGHTS["financial"] * s.financial_rating, 4)
