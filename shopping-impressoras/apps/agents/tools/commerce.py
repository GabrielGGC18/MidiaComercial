from decimal import Decimal

from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Product
from apps.dashboard import services as dash
from apps.integrations.health import integration_status
from apps.inventory.services import availability_map, low_stock_products
from apps.orders.models import Order

from . import tool

DAYS = {"type": "integer", "minimum": 1, "maximum": 365, "description": "Período em dias até hoje"}


def _money(v) -> str:
    return f"R$ {Decimal(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _now():
    return timezone.localtime().isoformat(timespec="minutes")


@tool("get_sales_report", "Faturamento, nº de vendas, ticket médio e comparação com o período anterior.",
      "sales.view_sale", {"type": "object", "properties": {"days": DAYS}})
def get_sales_report(days: int = 30):
    s = dash.compare(int(days))
    return {
        "as_of": _now(), "period_days": days, "revenue": _money(s["revenue"]), "sales": s["count"],
        "avg_ticket": _money(s["avg_ticket"]), "canceled": s["canceled"],
        "revenue_change_pct": None if s["revenue_delta"] is None else round(s["revenue_delta"], 1),
        "by_channel": {k: _money(v["revenue"]) for k, v in s["by_channel"].items()},
    }


@tool("get_top_products", "Produtos mais vendidos por faturamento.", "sales.view_sale",
      {"type": "object", "properties": {"days": DAYS, "limit": {"type": "integer", "maximum": 25}}})
def get_top_products(days: int = 30, limit: int = 5):
    start, end = dash.period(int(days))
    return {"as_of": _now(), "period_days": days, "items": [
        {"sku": r["product__sku"], "name": r["description"], "qty": float(r["qty"]), "revenue": _money(r["revenue"])}
        for r in dash.top_products(start, end, int(limit))
    ]}


@tool("get_inventory", "Disponibilidade online de produtos (busca por nome, SKU ou marca).", "inventory.view_inventorysnapshot",
      {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]})
def get_inventory(query: str = ""):
    qs = Product.objects.filter(active=True)
    for term in query.split():
        qs = qs.filter(Q(name__icontains=term) | Q(sku__icontains=term) | Q(brand__icontains=term))
    qs = qs[:10]
    amap = availability_map([p.id for p in qs])
    return {"as_of": _now(), "items": [
        {"sku": p.sku, "name": p.name, "available": None if amap[p.id].available is None else float(amap[p.id].available),
         "reserved": float(amap[p.id].reserved), "status": amap[p.id].label,
         "stock_as_of": amap[p.id].as_of.isoformat(timespec="minutes") if amap[p.id].as_of else None,
         "price": _money(p.price)}
        for p in qs
    ]}


@tool("get_low_stock_products", "Produtos com estoque baixo ou esgotados.", "inventory.view_inventorysnapshot",
      {"type": "object", "properties": {"threshold": {"type": "number"}}})
def get_low_stock_products(threshold: float | None = None):
    return {"as_of": _now(), "items": [
        {"sku": p.sku, "name": p.name, "available": float(a.available), "status": a.label}
        for p, a in low_stock_products(threshold)
    ]}


@tool("get_order_status", "Situação de pedidos online (um número específico ou os pendentes).", "orders.view_order",
      {"type": "object", "properties": {"number": {"type": "string"}}})
def get_order_status(number: str = ""):
    qs = Order.objects.filter(number=number.upper()) if number else Order.objects.filter(status=Order.Status.PENDING)
    return {"as_of": _now(), "orders": [
        {"number": o.number, "status": o.get_status_display(), "total": _money(o.total),
         "created": timezone.localtime(o.created_at).isoformat(timespec="minutes"), "erp_reference": o.erp_reference or None}
        for o in qs[:20]
    ]}


@tool("get_integration_status", "Saúde da integração com o SisPrinter e idade dos dados.", "integrations.view_integrationrun")
def get_integration_status():
    st = integration_status(check_adapter=False)
    return {"as_of": _now(), "adapter": st["adapter"], "simulated_data": st["is_mock"], "stock_fresh": st["stock_fresh"],
            "failures_24h": st["failures_24h"], "entities": {
                k: {"last_status": v["last_run"].status if v["last_run"] else None,
                    "age_minutes": None if v["age_seconds"] is None else round(v["age_seconds"] / 60, 1)}
                for k, v in st["entities"].items()}}


@tool("generate_report_link", "Gera link para exportar relatório de vendas (CSV ou XLSX).", "sales.view_sale",
      {"type": "object", "properties": {"days": DAYS, "format": {"type": "string", "enum": ["csv", "xlsx"]}}})
def generate_report_link(days: int = 30, format: str = "csv"):
    return {"as_of": _now(), "url": f"/painel/relatorios/vendas.{format}?dias={int(days)}",
            "note": "Download disponível para usuários com permissão de vendas."}
