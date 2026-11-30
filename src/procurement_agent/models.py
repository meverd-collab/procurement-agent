from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Any

@dataclass(frozen=True)
class Supplier:
    supplier_id: str
    name: str
    item: str
    unit_price: float
    volume_discount_pct: float
    discount_min_qty: int
    shipping_per_unit: float
    lead_time_days: int
    payment_terms_days: int
    credit_limit: float
    financial_rating: float
    quality: float
    on_time_rate: float
    late_fee_pct: float
    moq: int

@dataclass(frozen=True)
class InventoryItem:
    item: str
    on_hand: float
    on_order: float
    daily_demand: float
    demand_std: float
    order_cost: float
    holding_cost_per_unit_year: float

@dataclass
class SupplierEvaluation:
    supplier: Supplier
    landed_unit_cost: float = 0.0
    effective_unit_cost: float = 0.0
    credit_ok: bool = False
    max_qty: int = 0
    credit_notes: list[str] = field(default_factory=list)
    score: float = 0.0

@dataclass
class PurchaseProposal:
    item: str
    action: str
    supplier_name: str = ""
    quantity: int = 0
    order_date: str = ""
    unit_cost: float = 0.0
    total_cost: float = 0.0
    payment_terms_days: int = 0
    reorder_point: float = 0.0
    safety_stock: float = 0.0
    eoq_quantity: float = 0.0
    inventory_position: float = 0.0
    needs_approval: bool = True
    approval_reason: str = ""
    ranking: list[dict[str, Any]] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    explanation: str = ""
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
