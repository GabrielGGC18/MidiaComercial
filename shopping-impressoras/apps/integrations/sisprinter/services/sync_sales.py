from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from pydantic import ValidationError

from apps.integrations.models import ExternalProductMapping, SyncCheckpoint
from apps.sales.models import Sale, SaleItem

from ..schemas import ExternalSale
from .reconciliation import link_sale_to_order
from .runner import integration_run

OVERLAP = timedelta(hours=2)  # janela de sobreposição para não perder vendas lançadas com atraso


def upsert_sale(ext: ExternalSale, company_id: str, mapping: dict) -> str:
    defaults = {
        "sold_at": ext.sold_at, "status": ext.status, "channel": ext.channel,
        "gross_total": ext.gross_total, "discount_total": ext.discount_total, "net_total": ext.net_total,
        "customer_name": ext.customer_name[:120],
    }
    sale, created = Sale.objects.get_or_create(
        source="sisprinter", company_id=company_id, external_id=ext.external_id, defaults=defaults
    )
    result = "created" if created else "unchanged"
    if not created:
        changed = {k: v for k, v in defaults.items() if getattr(sale, k) != v}
        if changed:  # ex.: venda cancelada depois — atualiza status, mantém a trilha
            for k, v in changed.items():
                setattr(sale, k, v)
            sale.save()
            result = "updated"
    for it in ext.items:
        SaleItem.objects.update_or_create(
            sale=sale, external_item_id=it.external_item_id,
            defaults={
                "product_id": mapping.get(it.product_external_id), "description": it.description[:255],
                "quantity": it.quantity, "unit_price": it.unit_price, "discount": it.discount,
            },
        )
    if ext.order_reference:
        link_sale_to_order(sale, ext.order_reference)
    return result


def sync_sales(adapter, company_id: str = "1", trigger: str = "manual", start=None, end=None, records=None):
    with integration_run("sales", adapter.name if adapter else "batch", trigger) as ctx:
        cp, _ = SyncCheckpoint.objects.get_or_create(source="sisprinter", entity="sales")
        end = end or timezone.now()
        if start is None:
            start = (cp.last_success_at - OVERLAP) if cp.last_success_at else end - timedelta(days=90)
        mapping = dict(
            ExternalProductMapping.objects.filter(source="sisprinter", company_id=company_id)
            .values_list("external_id", "product_id")
        )
        source = records if records is not None else adapter.get_sales(start, end)
        for raw in source:
            ctx.counts["read"] += 1
            try:
                ext = raw if isinstance(raw, ExternalSale) else ExternalSale.model_validate(raw)
                with transaction.atomic():
                    ctx.counts[upsert_sale(ext, company_id, mapping)] += 1
            except (ValidationError, ValueError) as exc:
                ctx.reject(raw.get("external_id", "?") if isinstance(raw, dict) else "?", exc)
        # Checkpoint só avança se nada foi rejeitado (lote parcialmente inválido não avança cursor).
        if ctx.counts["rejected"] == 0:
            cp.last_success_at, cp.cursor = end, end.isoformat()
            cp.save()
        return ctx.run
