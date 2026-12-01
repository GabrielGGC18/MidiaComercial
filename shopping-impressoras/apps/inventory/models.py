from django.db import models

from apps.core.models import qty_field


class Location(models.Model):
    """Depósito/filial conforme o ERP."""

    external_id = models.CharField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    sells_online = models.BooleanField(default=True, help_text="Estoque conta para a loja virtual")

    def __str__(self):
        return self.name


class InventorySnapshot(models.Model):
    """Última posição conhecida de estoque por produto/local.

    `source_as_of` é a data informada pela origem; `received_at` é quando chegou ao Django.
    Estoque desconhecido = ausência de snapshot (diferente de quantidade zero).
    """

    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="snapshots")
    location = models.ForeignKey(Location, on_delete=models.PROTECT, related_name="snapshots")
    quantity = qty_field()
    source_as_of = models.DateTimeField()
    received_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "location"], name="uniq_snapshot_product_location")]
        verbose_name = "posição de estoque"
        verbose_name_plural = "posições de estoque"


class StockReservation(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Ativa"
        CONSUMED = "consumed", "Baixada no ERP"
        RELEASED = "released", "Liberada"
        EXPIRED = "expired", "Expirada"

    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="reservations")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="reservations")
    quantity = qty_field()
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "reserva de estoque"
