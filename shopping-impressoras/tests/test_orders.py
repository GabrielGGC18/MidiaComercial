from decimal import Decimal

import pytest

from apps.catalog.models import Product
from apps.inventory.models import StockReservation
from apps.inventory.services import availability
from apps.orders.models import Order
from apps.orders.services import CartLine, CheckoutError, cancel_order, confirm_order, place_order
from apps.sales.models import Sale

pytestmark = pytest.mark.django_db
CUSTOMER = {"customer_name": "Ana", "customer_email": "a@x.test", "customer_phone": "11999"}


def last_unit():
    return Product.objects.get(sku="IMP-L4260")  # mock: 1 unidade na loja


def test_two_orders_for_last_unit(synced):
    p = last_unit()
    assert availability(p.id).available == 1
    place_order([CartLine(p.id, Decimal(1))], CUSTOMER)
    with pytest.raises(CheckoutError):
        place_order([CartLine(p.id, Decimal(1))], CUSTOMER)
    assert availability(p.id).available == 0


def test_cancel_releases_reservation(synced):
    p = last_unit()
    o = place_order([CartLine(p.id, Decimal(1))], CUSTOMER)
    cancel_order(o)
    assert availability(p.id).available == 1


def test_confirm_and_reconcile_no_double_count(synced):
    p = last_unit()
    o = place_order([CartLine(p.id, Decimal(1))], CUSTOMER)
    confirm_order(o, "V999999")
    from apps.integrations.sisprinter.schemas import ExternalSale
    from apps.integrations.sisprinter.services.sync_sales import sync_sales
    from django.utils import timezone
    sync_sales(None, records=[ExternalSale(external_id="V999999", sold_at=timezone.now(), gross_total=p.price,
                                           net_total=p.price, order_reference=o.number)])
    o.refresh_from_db()
    assert o.status == Order.Status.RECONCILED
    assert Sale.objects.filter(order=o).count() == 1
    assert not StockReservation.objects.filter(order=o, status="active").exists()


def test_stale_stock_blocks_checkout(synced, settings):
    settings.SISPRINTER = {**settings.SISPRINTER, "STOCK_MAX_AGE_SECONDS": -1}
    with pytest.raises(CheckoutError):
        place_order([CartLine(Product.objects.get(sku="TON-CF258A").id, Decimal(1))], CUSTOMER)
