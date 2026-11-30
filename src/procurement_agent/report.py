from .models import PurchaseProposal
ICONS={"order_now":"🔴 سفارش در موعد فعلی","order_later":"🟢 سفارش در آینده","no_supplier":"⚠️ تأمین‌کننده واجد شرایط ندارد","insufficient_data":"⚠️ داده ناکافی"}

def to_markdown(proposals: list[PurchaseProposal]) -> str:
    lines=["# گزارش مدیر تأمین","","> این گزارش صرفاً پیشنهاد تصمیم‌یار است؛ هیچ سفارش، پرداخت یا تعهدی انجام نمی‌شود.","","| کالا | وضعیت | تأمین‌کننده | مقدار | تاریخ | هزینه واحد | مبلغ کل | تأیید انسانی |","|---|---|---|---:|---|---:|---:|---|"]
    for p in proposals:
        lines.append(f"| {p.item} | {ICONS[p.action]} | {p.supplier_name or '-'} | {p.quantity or '-'} | {p.order_date or '-'} | {p.unit_cost:,.2f} | {p.total_cost:,.2f} | {'الزامی' if p.needs_approval else 'خیر'} |")
    for p in proposals:
        lines += ["",f"## {p.item}","",p.explanation,""]
        if p.approval_reason: lines += ["**علت الزام تأیید:** "+p.approval_reason,""]
        if p.reasons: lines += ["**ملاحظات:**"]+[f"- {reason}" for reason in p.reasons]+[""]
        lines += ["**مقایسه تأمین‌کنندگان**","","| تأمین‌کننده | هزینه تمام‌شده | هزینه مؤثر | زمان تحویل | امتیاز | اعتبار |","|---|---:|---:|---:|---:|---|"]
        for r in p.ranking:
            score=f"{r['score']:.4f}" if r["score"] is not None else "-"
            lines.append(f"| {r['supplier']} | {r['landed_unit_cost']:,.2f} | {r['effective_unit_cost']:,.2f} | {r['lead_time_days']} روز | {score} | {'مجاز' if r['eligible'] else 'غیرمجاز'} {'; '.join(r['notes'])} |")
    return "\n".join(lines)+"\n"
