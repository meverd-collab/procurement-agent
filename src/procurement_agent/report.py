from __future__ import annotations
from .models import PurchaseProposal

ICON = {"order_now": "🔴 Order now", "order_later": "🟢 Order later", "no_supplier": "⚠️ No supplier"}


def to_markdown(proposals: list[PurchaseProposal]) -> str:
    lines = ["# Procurement Report", "",
             "| Item | Action | Supplier | Qty | Date | Unit cost | Total | Terms | Approval |",
             "|---|---|---|---|---|---|---|---|---|"]
    for p in proposals:
        lines.append(f"| {p.item} | {ICON[p.action]} | {p.supplier_name or '-'} | {p.quantity or '-'} | "
                     f"{p.order_date or '-'} | {p.unit_cost:.2f} | {p.total_cost:,.0f} | "
                     f"Net {p.payment_terms_days} | {'YES' if p.needs_approval else 'no'} |")
    for p in proposals:
        lines += ["", f"## {p.item}", "", p.explanation, "", "**Supplier comparison**", "",
                  "| Supplier | Landed | Effective | Lead time | Score | Eligible |",
                  "|---|---|---|---|---|---|"]
        for r in p.ranking:
            sc = f"{r['score']:.2f}" if r["score"] is not None else "-"
            lines.append(f"| {r['supplier']} | {r['landed_unit_cost']:.2f} | {r['effective_unit_cost']:.2f} | "
                         f"{r['lead_time_days']}d | {sc} | {'yes' if r['eligible'] else 'no: ' + '; '.join(r['notes'])} |")
    return "\n".join(lines) + "\n"
