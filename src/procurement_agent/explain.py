"""Local deterministic Persian explanation; never calls an LLM."""
from .models import PurchaseProposal

def explain(p: PurchaseProposal) -> str:
    if p.action=="no_supplier": return "تأمین‌کننده واجد شرایط پیدا نشد. "+" ".join(p.reasons)
    if p.action=="insufficient_data": return "اطلاعات کافی برای برنامه‌ریزی سفارش وجود ندارد. "+" ".join(p.reasons)
    when="اکنون" if p.action=="order_now" else f"در تاریخ {p.order_date}"
    return f"پیشنهاد تهیه {p.quantity} واحد {p.item} از {p.supplier_name}، {when}، با هزینه تمام‌شده واحد {p.unit_cost:,.2f} و مبلغ کل {p.total_cost:,.2f} است. این پیشنهاد حتماً به تأیید انسانی نیاز دارد. "+" ".join(p.reasons)
