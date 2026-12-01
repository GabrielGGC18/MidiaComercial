from django.db import models

from apps.core.models import TimeStamped, money_field, qty_field


class Sale(TimeStamped):
    """Venda registrada no ERP (presencial ou online já lançada)."""

    class Status(models.TextChoices):
        COMPLETED = "completed", "Concluída"
        CANCELED = "canceled", "Cancelada"
        RETURNED = "returned", "Devolvida"

    class Channel(models.TextChoices):
        STORE = "store", "Balcão"
        ONLINE = "online", "Loja virtual"
        PHONE = "phone", "Telefone/WhatsApp"

    source = models.CharField(max_length=20, default="sisprinter")
    company_id = models.CharField(max_length=20, default="1")
    external_id = models.CharField(max_length=60)
    sold_at = models.DateTimeField(db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.COMPLETED, db_index=True)
    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.STORE)
    gross_total = money_field()
    discount_total = money_field(default=0)
    net_total = money_field()
    customer_name = models.CharField(max_length=120, blank=True)
    # Conciliação: pedido online que originou esta venda (evita dupla contagem).
    order = models.OneToOneField("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="erp_sale")

    class Meta:
        ordering = ["-sold_at"]
        constraints = [
            models.UniqueConstraint(fields=["source", "company_id", "external_id"], name="uniq_sale_external")
        ]
        verbose_name = "venda"

    def __str__(self):
        return f"Venda {self.external_id}"


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="items")
    external_item_id = models.CharField(max_length=60)
    product = models.ForeignKey("catalog.Product", null=True, on_delete=models.SET_NULL, related_name="sale_items")
    description = models.CharField(max_length=255)
    quantity = qty_field()
    unit_price = money_field()
    discount = money_field(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["sale", "external_item_id"], name="uniq_sale_item")]

    @property
    def total(self):
        return self.quantity * self.unit_price - self.discount
