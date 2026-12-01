import secrets

from django.db import models
from django.urls import reverse

from apps.core.models import TimeStamped, money_field, qty_field


class Order(TimeStamped):
    """Pedido online. Fluxo inicial (8.1): fica pendente até um funcionário confirmar no ERP."""

    class Status(models.TextChoices):
        PENDING = "pending", "Aguardando confirmação"
        CONFIRMED = "confirmed", "Confirmado no ERP"
        RECONCILED = "reconciled", "Conciliado"
        SHIPPED = "shipped", "Enviado / retirado"
        CANCELED = "canceled", "Cancelado"

    class PaymentStatus(models.TextChoices):
        NONE = "none", "Sem pagamento"
        AUTHORIZED = "authorized", "Autorizado"
        CAPTURED = "captured", "Capturado"
        REFUNDED = "refunded", "Estornado"

    class Fulfillment(models.TextChoices):
        PICKUP = "pickup", "Retirar na loja"
        DELIVERY = "delivery", "Entrega"

    number = models.CharField(max_length=20, unique=True, editable=False)
    public_token = models.CharField(max_length=32, unique=True, editable=False)
    customer_name = models.CharField(max_length=120)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=30)
    customer_document = models.CharField(max_length=20, blank=True)
    fulfillment = models.CharField(max_length=10, choices=Fulfillment.choices, default=Fulfillment.PICKUP)
    address = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    payment_status = models.CharField(max_length=12, choices=PaymentStatus.choices, default=PaymentStatus.NONE)
    total = money_field(default=0)
    erp_reference = models.CharField(max_length=60, blank=True, db_index=True)
    confirmed_by = models.ForeignKey("auth.User", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "pedido"

    def __str__(self):
        return self.number

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = "SI" + secrets.token_hex(4).upper()
        if not self.public_token:
            self.public_token = secrets.token_urlsafe(16)[:32]
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("store:order", args=[self.public_token])


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    name = models.CharField(max_length=255)
    quantity = qty_field()
    unit_price = money_field()

    @property
    def total(self):
        return self.quantity * self.unit_price
