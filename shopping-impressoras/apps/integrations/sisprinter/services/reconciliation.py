"""Conciliação entre pedidos online (Django) e vendas registradas no ERP."""
from django.db import transaction

from apps.inventory.models import StockReservation
from apps.orders.models import Order


@transaction.atomic
def link_sale_to_order(sale, order_reference: str) -> Order | None:
    """Associa a venda ao pedido e baixa as reservas — evita contar duas vezes estoque e faturamento."""
    order = (
        Order.objects.select_for_update()
        .filter(number=order_reference.strip().upper()).first()
        or Order.objects.select_for_update().filter(erp_reference=order_reference.strip()).first()
    )
    if order is None:
        return None
    if sale.order_id != order.pk:
        sale.order = order
        sale.channel = sale.Channel.ONLINE
        sale.save(update_fields=["order", "channel", "updated_at"])
    if order.status in (Order.Status.PENDING, Order.Status.CONFIRMED):
        order.status = Order.Status.RECONCILED
        order.erp_reference = order.erp_reference or sale.external_id
        order.save(update_fields=["status", "erp_reference", "updated_at"])
    StockReservation.objects.filter(order=order, status=StockReservation.Status.ACTIVE).update(
        status=StockReservation.Status.CONSUMED
    )
    return order
