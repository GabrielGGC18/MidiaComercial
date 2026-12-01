from django.db import transaction
from django.utils import timezone
from pydantic import ValidationError

from apps.integrations.models import ExternalProductMapping, SyncCheckpoint
from apps.inventory.models import InventorySnapshot, Location

from ..schemas import ExternalInventory
from .runner import integration_run


def sync_inventory(adapter, company_id: str = "1", trigger: str = "manual", records=None):
    """Snapshot completo. Produto ausente na leitura NÃO é zerado (leitura pode ser parcial)."""
    with integration_run("inventory", adapter.name if adapter else "batch", trigger) as ctx:
        mapping = dict(
            ExternalProductMapping.objects.filter(source="sisprinter", company_id=company_id)
            .values_list("external_id", "product_id")
        )
        locations = {loc.external_id: loc for loc in Location.objects.all()}
        source = records if records is not None else adapter.get_inventory()
        for raw in source:
            ctx.counts["read"] += 1
            try:
                ext = raw if isinstance(raw, ExternalInventory) else ExternalInventory.model_validate(raw)
                product_id = mapping.get(ext.product_external_id)
                if product_id is None:
                    ctx.reject(ext.product_external_id, "produto ainda não importado")
                    continue
                loc = locations.get(ext.location_external_id)
                if loc is None:
                    loc = locations[ext.location_external_id] = Location.objects.create(
                        external_id=ext.location_external_id, name=ext.location_name
                    )
                with transaction.atomic():
                    snap = InventorySnapshot.objects.select_for_update().filter(product_id=product_id, location=loc).first()
                    if snap and snap.source_as_of > ext.as_of:
                        ctx.counts["unchanged"] += 1  # dado mais antigo que o atual: ignora
                        continue
                    if snap is None:
                        InventorySnapshot.objects.create(
                            product_id=product_id, location=loc, quantity=ext.quantity, source_as_of=ext.as_of
                        )
                        ctx.counts["created"] += 1
                    else:
                        snap.quantity, snap.source_as_of = ext.quantity, ext.as_of
                        snap.save()
                        ctx.counts["updated"] += 1
            except (ValidationError, ValueError) as exc:
                ctx.reject(raw.get("product_external_id", "?") if isinstance(raw, dict) else "?", exc)
        SyncCheckpoint.objects.update_or_create(
            source="sisprinter", entity="inventory", defaults={"last_success_at": timezone.now()}
        )
        return ctx.run
