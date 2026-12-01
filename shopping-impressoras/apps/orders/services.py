"""Checkout com reserva local (seção 8). A reserva protege contra concorrência ONLINE;
não impede venda presencial simultânea — por isso o pedido nasce PENDENTE até confirmação no ERP."""
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Product
from apps.inventory.models import StockReservation
from apps.inventory.services import availability_map

from .models import Order, OrderItem


class CheckoutError(Exception):
    pass


@dataclass
class CartLine:
    product_id: int
    quantity: Decimal


@transaction.atomic
def place_order(lines: list[CartLine], customer: dict) -> Order:
    if not lines:
        raise CheckoutError("Carrinho vazio.")
    ids = sorted({line.product_id for line in lines})
    # Bloqueia as linhas dos produtos em ordem fixa (evita deadlock) — no PostgreSQL vira SELECT ... FOR UPDATE.
    products = {p.id: p for p in Product.objects.select_for_update().filter(id__in=ids, active=True, published=True)}
    amap = availability_map(ids)
    for line in lines:
        p = products.get(line.product_id)
        if p is None:
            raise CheckoutError("Um dos produtos não está mais disponível.")
        if line.quantity <= 0:
            raise CheckoutError("Quantidade inválida.")
        a = amap[p.id]
        is_service = p.unit == "SV"
        if not is_service:
            if not a.can_sell:
                raise CheckoutError(f"{p.name}: {a.label.lower()}.")
            if line.quantity > a.available:
                raise CheckoutError(f"{p.name}: só temos {int(a.available)} disponível(is) para compra online.")
    order = Order.objects.create(**customer)
    expires = timezone.now() + timedelta(minutes=settings.STORE["RESERVATION_MINUTES"])
    total = Decimal("0")
    for line in lines:
        p = products[line.product_id]
        OrderItem.objects.create(order=order, product=p, name=p.name, quantity=line.quantity, unit_price=p.price)
        total += line.quantity * p.price
        if p.unit != "SV":
            StockReservation.objects.create(order=order, product=p, quantity=line.quantity, expires_at=expires)
    order.total = total
    order.save(update_fields=["total"])
    return order


@transaction.atomic
def confirm_order(order: Order, erp_reference: str, user=None) -> Order:
    """Funcionário conferiu estoque e registrou a venda no SisPrinter."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING:
        raise CheckoutError("Apenas pedidos pendentes podem ser confirmados.")
    if not erp_reference.strip():
        raise CheckoutError("Informe o número da venda no SisPrinter.")
    order.status, order.erp_reference, order.confirmed_by = Order.Status.CONFIRMED, erp_reference.strip(), user
    order.save()
    # Mantém a reserva até a próxima sincronização refletir a baixa (evita janela sem proteção).
    StockReservation.objects.filter(order=order, status=StockReservation.Status.ACTIVE).update(
        expires_at=timezone.now() + timedelta(hours=24)
    )
    from apps.sales.models import Sale
    sale = Sale.objects.filter(external_id=order.erp_reference, order__isnull=True).first()
    if sale:
        from apps.integrations.sisprinter.services.reconciliation import link_sale_to_order
        link_sale_to_order(sale, order.number)
        order.refresh_from_db()
    return order


@transaction.atomic
def cancel_order(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status in (Order.Status.RECONCILED, Order.Status.SHIPPED):
        raise CheckoutError("Pedido já conciliado com o ERP: cancele pelo SisPrinter.")
    order.status = Order.Status.CANCELED
    order.save(update_fields=["status", "updated_at"])
    StockReservation.objects.filter(order=order, status=StockReservation.Status.ACTIVE).update(
        status=StockReservation.Status.RELEASED
    )
    return order


def expire_reservations() -> int:
    return StockReservation.objects.filter(
        status=StockReservation.Status.ACTIVE, expires_at__lte=timezone.now(), order__status=Order.Status.PENDING
    ).update(status=StockReservation.Status.EXPIRED)
