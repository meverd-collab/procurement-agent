# Procurement Agent (مدیر تأمین)

یک عامل خرید که چهار کار انجام می‌دهد:

| وظیفه | ماژول |
|---|---|
| شناسایی تأمین‌کنندگان | `sourcing_agent` |
| مقایسه قیمت خرید (قیمت نهایی با حمل، تخفیف حجمی و ارزش شرایط پرداخت) | `price_agent` |
| بررسی شرایط اعتباری (امتیاز مالی، سقف اعتبار، Net days) | `credit_agent` |
| پیشنهاد زمان و مقدار خرید (EOQ، safety stock، نقطه سفارش) | `planner_agent` |

## اصل طراحی
- **محاسبه‌ها قطعی و با کد انجام می‌شوند** (قابل تست، بدون توهم).
- **Claude فقط توضیح می‌نویسد** و اختیاری است؛ بدون `ANTHROPIC_API_KEY` هم پروژه کار می‌کند.
- سفارش بالای `APPROVAL_THRESHOLD` (پیش‌فرض ۲۵٬۰۰۰) یا سفارشی که به‌خاطر سقف اعتبار کم شده، **نیازمند تأیید انسانی** است.

## اجرا روی GitHub
1. ریپو را بسازید و این پوشه را push کنید.
2. (اختیاری) در `Settings → Secrets and variables → Actions` یک secret با نام `ANTHROPIC_API_KEY` اضافه کنید.
3. تب **Actions → Procurement Agent → Run workflow**. گزارش در صفحه Summary همان اجرا و در Artifacts ظاهر می‌شود.
4. اجرای خودکار: روزهای کاری ساعت ۰۵:۰۰ UTC، و هر بار که فایل‌های `data/` تغییر کنند.
5. توسعه آنلاین: **Code → Codespaces → Create**.

## اجرای محلی
```bash
pip install -r requirements.txt
python main.py          # گزارش در output/report.md
python -m pytest -q
```

## داده‌ها
- `data/suppliers.csv`: قیمت، تخفیف حجمی، لیدتایم، شرایط پرداخت، سقف اعتبار، امتیاز مالی، کیفیت، MOQ
- `data/inventory.csv`: موجودی، تقاضای روزانه، انحراف معیار تقاضا، هزینه سفارش و نگهداری

برای داده واقعی فقط این دو CSV را عوض کنید (یا `load_*` در `tools.py` را به ERP/API وصل کنید).

## مسیر توسعه
- اتصال به ERP/دیتابیس به‌جای CSV
- جست‌وجوی تأمین‌کننده جدید از وب (Sourcing با Claude + web search)
- باز کردن خودکار GitHub Issue برای سفارش‌های نیازمند تأیید
- اتصال به Inventory/Demand Agent برای پیش‌بینی تقاضا
