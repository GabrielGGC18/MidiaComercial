from django.db import transaction
from django.utils import timezone
from pydantic import ValidationError

from apps.catalog.models import Category, Product
from apps.integrations.models import ExternalProductMapping, SyncCheckpoint

from ..mapper import product_fields
from ..schemas import ExternalProduct
from .runner import integration_run


def upsert_product(ext: ExternalProduct, company_id: str, now=None) -> str:
    """Idempotente: mesmo external_id => mesmo produto. Retorna created|updated|unchanged."""
    now = now or timezone.now()
    fields = product_fields(ext)
    mapping = (
        ExternalProductMapping.objects.select_related("product")
        .filter(source="sisprinter", company_id=company_id, external_id=ext.external_id)
        .first()
    )
    if mapping is None:
        category = Category.objects.filter(slug=ext.category_hint).first() if ext.category_hint else None
        product = Product.objects.create(**fields, category=category, erp_synced_at=now)
        ExternalProductMapping.objects.create(company_id=company_id, external_id=ext.external_id, product=product)
        return "created"
    product = mapping.product
    changed = [k for k, v in fields.items() if getattr(product, k) != v]
    if not changed:
        Product.objects.filter(pk=product.pk).update(erp_synced_at=now)
        return "unchanged"
    for k in changed:
        setattr(product, k, fields[k])
    product.erp_synced_at = now
    product.save(update_fields=[*changed, "erp_synced_at", "updated_at"])
    return "updated"


def sync_products(adapter, company_id: str = "1", trigger: str = "manual", records=None):
    """`records` permite processar um lote já recebido (conector local) em vez de ler do adapter."""
    with integration_run("products", adapter.name if adapter else "batch", trigger) as ctx:
        source = records if records is not None else adapter.get_products()
        now = timezone.now()
        for raw in source:
            ctx.counts["read"] += 1
            try:
                ext = raw if isinstance(raw, ExternalProduct) else ExternalProduct.model_validate(raw)
                with transaction.atomic():
                    ctx.counts[upsert_product(ext, company_id, now)] += 1
            except (ValidationError, ValueError) as exc:
                ctx.reject(getattr(raw, "external_id", None) or (raw.get("external_id") if isinstance(raw, dict) else "?"), exc)
        SyncCheckpoint.objects.update_or_create(
            source="sisprinter", entity="products", defaults={"last_success_at": now, "cursor": now.isoformat()}
        )
        return ctx.run
