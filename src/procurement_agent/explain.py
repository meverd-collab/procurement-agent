"""Optional LLM layer. Numbers come from code; Claude only explains them.
Without ANTHROPIC_API_KEY a template explanation is used."""
from __future__ import annotations
import json
import os
from dataclasses import asdict

from .models import PurchaseProposal

MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")


def _fallback(p: PurchaseProposal) -> str:
    if p.action == "no_supplier":
        return "No eligible supplier. " + "; ".join(r.rstrip(".") for r in p.reasons) + "."
    when = "now" if p.action == "order_now" else f"on {p.order_date}"
    return (f"Order {p.quantity} units of {p.item} from {p.supplier_name} {when} at "
            f"{p.unit_cost:.2f} per unit (total {p.total_cost:,.0f}). " + "; ".join(r.rstrip(".") for r in p.reasons) + ".")


def explain(p: PurchaseProposal) -> str:
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return _fallback(p)
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        msg = client.messages.create(
            model=MODEL, max_tokens=400,
            system=("You are a procurement analyst. Explain the purchase proposal in 3-4 "
                    "sentences for a manager, in English. Use ONLY the numbers given. "
                    "Do not invent facts. Mention risks and whether approval is needed."),
            messages=[{"role": "user", "content": json.dumps(asdict(p), ensure_ascii=False)}])
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
    except Exception as exc:  # network/quota errors must not break the run
        return _fallback(p) + f" (LLM unavailable: {type(exc).__name__})"
