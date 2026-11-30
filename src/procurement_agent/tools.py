"""Validated deterministic procurement calculations; no network or LLM calls."""
from __future__ import annotations
import csv, math, os
from pathlib import Path
from typing import Iterable
from .models import InventoryItem, Supplier

Z_SERVICE_LEVEL = float(os.getenv("SERVICE_LEVEL_Z", "1.65"))
ANNUAL_COST_OF_CAPITAL = float(os.getenv("ANNUAL_COST_OF_CAPITAL", "0"))
COST_SCORE_REFERENCE = float(os.getenv("COST_SCORE_REFERENCE", "60"))
LEAD_TIME_REFERENCE_DAYS = float(os.getenv("LEAD_TIME_REFERENCE_DAYS", "14"))

def _number(row: dict, key: str, cast=float):
    try: return cast(row[key])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid or missing CSV field '{key}': {row.get(key)!r}") from exc

def _read(path: str | Path) -> list[dict[str, str]]:
    path = Path(path)
    if not path.is_file(): raise FileNotFoundError(f"Required data file not found: {path}")
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames: raise ValueError(f"CSV has no header: {path}")
        return list(reader)

def _bounded(name: str, value: float, low: float, high: float | None = None) -> None:
    if not math.isfinite(value) or value < low or (high is not None and value > high):
        limit = f" and <= {high}" if high is not None else ""
        raise ValueError(f"{name} must be finite, >= {low}{limit}; got {value}")

def load_suppliers(path: str | Path) -> list[Supplier]:
    suppliers, seen = [], set()
    for row in _read(path):
        supplier = Supplier(
            supplier_id=row.get("supplier_id", "").strip(), name=row.get("name", "").strip(), item=row.get("item", "").strip(),
            unit_price=_number(row,"unit_price"), volume_discount_pct=_number(row,"volume_discount_pct"),
            discount_min_qty=_number(row,"discount_min_qty",int), shipping_per_unit=_number(row,"shipping_per_unit"),
            lead_time_days=_number(row,"lead_time_days",int), payment_terms_days=_number(row,"payment_terms_days",int),
            credit_limit=_number(row,"credit_limit"), financial_rating=_number(row,"financial_rating"),
            quality=_number(row,"quality"), on_time_rate=_number(row,"on_time_rate"),
            late_fee_pct=_number(row,"late_fee_pct"), moq=_number(row,"moq",int))
        if not supplier.supplier_id or not supplier.name or not supplier.item: raise ValueError("Supplier ID, name and item are required.")
        if supplier.supplier_id in seen: raise ValueError(f"Duplicate supplier_id: {supplier.supplier_id}")
        seen.add(supplier.supplier_id)
        for name, value, low, high in [
            ("unit_price",supplier.unit_price,0.000001,None),("volume_discount_pct",supplier.volume_discount_pct,0,100),
            ("discount_min_qty",supplier.discount_min_qty,0,None),("shipping_per_unit",supplier.shipping_per_unit,0,None),
            ("lead_time_days",supplier.lead_time_days,0,None),("payment_terms_days",supplier.payment_terms_days,0,None),
            ("credit_limit",supplier.credit_limit,0,None),("financial_rating",supplier.financial_rating,0,1),
            ("quality",supplier.quality,0,1),("on_time_rate",supplier.on_time_rate,0,1),
            ("late_fee_pct",supplier.late_fee_pct,0,None),("moq",supplier.moq,1,None)]: _bounded(name,value,low,high)
        suppliers.append(supplier)
    return suppliers

def load_inventory(path: str | Path) -> list[InventoryItem]:
    items, seen = [], set()
    for row in _read(path):
        item = InventoryItem(item=row.get("item","").strip(), on_hand=_number(row,"on_hand"), on_order=_number(row,"on_order"),
            daily_demand=_number(row,"daily_demand"), demand_std=_number(row,"demand_std"),
            order_cost=_number(row,"order_cost"), holding_cost_per_unit_year=_number(row,"holding_cost_per_unit_year"))
        if not item.item or item.item in seen: raise ValueError(f"Inventory item name is blank or duplicated: {item.item!r}")
        seen.add(item.item)
        for name in ("on_hand","on_order","daily_demand","demand_std","order_cost","holding_cost_per_unit_year"):
            _bounded(name,getattr(item,name),0)
        items.append(item)
    return items

def eoq(daily_demand: float, order_cost: float, holding_cost_year: float) -> float:
    for name,value in (("daily_demand",daily_demand),("order_cost",order_cost),("holding_cost_year",holding_cost_year)): _bounded(name,value,0)
    annual = daily_demand * 365
    if annual == 0 or order_cost == 0 or holding_cost_year == 0: return 0.0
    return math.sqrt(2 * annual * order_cost / holding_cost_year)

def safety_stock(demand_std: float, lead_time_days: float, z: float = Z_SERVICE_LEVEL) -> float:
    _bounded("demand_std",demand_std,0); _bounded("lead_time_days",lead_time_days,0); _bounded("service_level_z",z,0)
    return z * demand_std * math.sqrt(lead_time_days)

def reorder_point(daily_demand: float, lead_time_days: float, ss: float) -> float:
    _bounded("daily_demand",daily_demand,0); _bounded("lead_time_days",lead_time_days,0); _bounded("safety_stock",ss,0)
    return daily_demand * lead_time_days + ss

def landed_unit_cost(s: Supplier, qty: int) -> float:
    if qty < 1: raise ValueError("Quantity must be at least 1.")
    price=s.unit_price
    if s.discount_min_qty > 0 and qty >= s.discount_min_qty: price *= 1-s.volume_discount_pct/100
    return price+s.shipping_per_unit

def effective_unit_cost(s: Supplier, qty: int, annual_cost_of_capital: float | None = None) -> float:
    # Late fees are not priced without a known probability and duration of late payment.
    rate=ANNUAL_COST_OF_CAPITAL if annual_cost_of_capital is None else annual_cost_of_capital
    _bounded("annual_cost_of_capital",rate,0,5)
    landed=landed_unit_cost(s,qty)
    return max(0.0,landed-landed*rate*s.payment_terms_days/365)

def credit_capacity(s: Supplier, landed_cost_per_unit: float) -> int:
    _bounded("landed_cost_per_unit",landed_cost_per_unit,0.000001)
    return math.floor(s.credit_limit/landed_cost_per_unit)

def credit_check(s: Supplier, qty: int, landed_cost_per_unit: float) -> tuple[bool,int,list[str]]:
    if qty < 1: raise ValueError("Quantity must be at least 1.")
    cap=credit_capacity(s,landed_cost_per_unit); notes=[]
    if s.financial_rating < 0.5: notes.append(f"Financial rating below policy minimum: {s.financial_rating:.2f} < 0.50.")
    if cap < s.moq: notes.append(f"Credit limit supports {cap} units, below MOQ {s.moq}.")
    if qty > cap >= s.moq: notes.append(f"Credit limit caps this quantity at {cap} units (planned {qty}).")
    notes.append("Prepayment terms; no supplier credit period." if s.payment_terms_days==0 else f"Payment terms: {s.payment_terms_days} days.")
    if s.late_fee_pct>0: notes.append(f"Late fee {s.late_fee_pct}% is disclosed but not priced: late-payment probability and duration are unknown.")
    return s.financial_rating>=0.5 and cap>=s.moq,cap,notes

def score_suppliers(evaluations: Iterable, reference_qty: int = 1) -> None:
    # Fixed reference scoring avoids min-max scores changing when the candidate list changes.
    evals=list(evaluations)
    if not evals: return
    _bounded("cost_score_reference", COST_SCORE_REFERENCE, 0.000001)
    _bounded("lead_time_reference_days", LEAD_TIME_REFERENCE_DAYS, 0.000001)
    for e in evals:
        s=e.supplier
        cost_score=min(1.0,COST_SCORE_REFERENCE/e.effective_unit_cost) if e.effective_unit_cost>0 else 0.0
        lead_score=min(1.0,LEAD_TIME_REFERENCE_DAYS/max(float(s.lead_time_days),1.0))
        e.score=round(0.40*cost_score+0.15*s.quality+0.15*s.on_time_rate+0.15*s.financial_rating+0.15*lead_score,4)
