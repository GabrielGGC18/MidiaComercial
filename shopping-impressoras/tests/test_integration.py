from decimal import Decimal

import pytest
from django.conf import settings

from apps.catalog.models import Product
from apps.integrations.models import IntegrationRun
from apps.integrations.sisprinter.adapters.mock import MockAdapter
from apps.integrations.sisprinter.exceptions import AdapterUnavailable
from apps.integrations.sisprinter.services import run_sync
from apps.integrations.sisprinter.services.sync_sales import sync_sales
from apps.sales.models import Sale

pytestmark = pytest.mark.django_db


def test_import_twice_is_idempotent(synced):
    n_products, n_sales = Product.objects.count(), Sale.objects.count()
    run_sync("products", MockAdapter())
    run_sync("sales", MockAdapter())
    assert Product.objects.count() == n_products == 22
    assert Sale.objects.count() == n_sales


def test_sync_does_not_overwrite_web_fields(synced):
    p = Product.objects.get(sku="IMP-L3250")
    p.web_price, p.description, p.image_url = Decimal("999"), "Texto da loja", "https://x.test/a.jpg"
    p.save()
    run_sync("products", MockAdapter())
    p.refresh_from_db()
    assert (p.web_price, p.description, p.image_url) == (Decimal("999.00"), "Texto da loja", "https://x.test/a.jpg")


def test_category_hint_assigned(synced):
    assert Product.objects.get(sku="IMP-L3250").category.slug == "impressoras"


def test_adapter_failure_is_recorded(db):
    with pytest.raises(AdapterUnavailable):
        run_sync("products", MockAdapter(fail=True))
    assert IntegrationRun.objects.get().status == "failed"


def test_canceled_sale_updates_status(synced):
    ext = next(iter(MockAdapter().get_sales(*_range())))
    canceled = ext.model_copy(update={"status": "canceled"})
    sync_sales(None, records=[canceled])
    assert Sale.objects.get(external_id=ext.external_id).status == "canceled"


def test_partial_batch_does_not_advance_checkpoint(synced):
    from apps.integrations.models import SyncCheckpoint
    before = SyncCheckpoint.objects.get(entity="sales").last_success_at
    run = sync_sales(None, records=[{"external_id": "", "sold_at": "x"}])
    assert run.status == "partial"
    assert SyncCheckpoint.objects.get(entity="sales").last_success_at == before


def test_batch_endpoint_idempotent(client, synced, settings):
    settings.SISPRINTER = {**settings.SISPRINTER, "CONNECTOR_TOKEN": "tok-123"}
    body = {"batch_id": "lote-00000001", "entity": "inventory", "items": [
        {"product_external_id": "1001", "location_external_id": "1", "quantity": "7", "as_of": "2099-01-01T10:00:00-03:00"}]}
    h = {"HTTP_AUTHORIZATION": "Connector tok-123"}
    r1 = client.post("/api/v1/integrations/sisprinter/batches/", body, content_type="application/json", **h)
    r2 = client.post("/api/v1/integrations/sisprinter/batches/", body, content_type="application/json", **h)
    assert r1.status_code == 201 and r2.json()["duplicate"] is True
    bad = client.post("/api/v1/integrations/sisprinter/batches/", body, content_type="application/json",
                      HTTP_AUTHORIZATION="Connector errado")
    assert bad.status_code in (401, 403)


def _range():
    from datetime import timedelta

    from django.utils import timezone
    return timezone.now() - timedelta(days=90), timezone.now()
