"""Indicadores calculados no backend (o agente de IA consome estes serviços, nunca SQL livre)."""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.orders.models import Order
from apps.sales.models import Sale, SaleItem


def period(days: int = 30):
    end = timezone.now()
    return end - timedelta(days=days), end


def sales_summary(start, end) -> dict:
    """Faturamento = vendas concluídas no ERP (inclui pedidos online já conciliados — sem dupla contagem)."""
    qs = Sale.objects.filter(sold_at__gte=start, sold_at__lt=end)
    done = qs.filter(status=Sale.Status.COMPLETED)
    agg = done.aggregate(revenue=Sum("net_total"), n=Count("id"), discount=Sum("discount_total"))
    revenue, n = agg["revenue"] or Decimal("0"), agg["n"]
    by_channel = {
        row["channel"]: {"revenue": row["r"], "count": row["c"]}
        for row in done.values("channel").annotate(r=Sum("net_total"), c=Count("id"))
    }
    return {
        "start": start, "end": end, "revenue": revenue, "count": n,
        "avg_ticket": (revenue / n).quantize(Decimal("0.01")) if n else Decimal("0"),
        "discount": agg["discount"] or Decimal("0"),
        "canceled": qs.filter(status=Sale.Status.CANCELED).count(),
        "by_channel": by_channel,
    }


def compare(days: int = 30) -> dict:
    start, end = period(days)
    cur = sales_summary(start, end)
    prev = sales_summary(start - (end - start), start)
    def delta(a, b):
        return None if not b else float((a - b) / b * 100)
    cur["revenue_delta"] = delta(cur["revenue"], prev["revenue"])
    cur["count_delta"] = delta(Decimal(cur["count"]), Decimal(prev["count"]))
    cur["ticket_delta"] = delta(cur["avg_ticket"], prev["avg_ticket"])
    return cur


def daily_revenue(start, end) -> list[dict]:
    rows = (
        Sale.objects.filter(sold_at__gte=start, sold_at__lt=end, status=Sale.Status.COMPLETED)
        .annotate(day=TruncDate("sold_at")).values("day").annotate(total=Sum("net_total"), n=Count("id")).order_by("day")
    )
    by_day = {r["day"]: r for r in rows}
    out, d = [], start.date()
    while d <= end.date():
        r = by_day.get(d)
        out.append({"day": d, "total": r["total"] if r else Decimal("0"), "count": r["n"] if r else 0})
        d += timedelta(days=1)
    return out


def top_products(start, end, limit: int = 10) -> list[dict]:
    return list(
        SaleItem.objects.filter(sale__sold_at__gte=start, sale__sold_at__lt=end, sale__status=Sale.Status.COMPLETED)
        .values("product_id", "product__sku", "description")
        .annotate(qty=Sum("quantity"), revenue=Sum(F("quantity") * F("unit_price") - F("discount")))
        .order_by("-revenue")[:limit]
    )


def orders_overview() -> dict:
    qs = Order.objects.all()
    return {
        "pending": qs.filter(status=Order.Status.PENDING).count(),
        "confirmed": qs.filter(status=Order.Status.CONFIRMED).count(),
        "reconciled": qs.filter(status=Order.Status.RECONCILED).count(),
        "pending_total": qs.filter(status=Order.Status.PENDING).aggregate(t=Sum("total"))["t"] or Decimal("0"),
    }
