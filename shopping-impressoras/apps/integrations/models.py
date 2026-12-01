from django.db import models


class ExternalProductMapping(models.Model):
    """Identificador externo é único por origem+empresa; SKU/código de barras não são presumidos únicos."""

    source = models.CharField(max_length=20, default="sisprinter")
    company_id = models.CharField(max_length=20, default="1")
    external_id = models.CharField(max_length=60)
    product = models.OneToOneField("catalog.Product", on_delete=models.CASCADE, related_name="external")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "company_id", "external_id"], name="uniq_external_product")
        ]


class IntegrationRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Em execução"
        SUCCESS = "success", "Sucesso"
        PARTIAL = "partial", "Parcial"
        FAILED = "failed", "Falhou"
        SKIPPED = "skipped", "Ignorada (já em execução)"

    source = models.CharField(max_length=20, default="sisprinter")
    entity = models.CharField(max_length=20, db_index=True)  # products | inventory | sales
    adapter = models.CharField(max_length=20)
    trigger = models.CharField(max_length=20, default="manual")  # manual | schedule | batch | api
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RUNNING)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    counts = models.JSONField(default=dict)  # {"read": 0, "created": 0, "updated": 0, "rejected": 0}
    error_summary = models.TextField(blank=True)
    rejections = models.JSONField(default=list)  # [{"ref": ..., "error": ...}] sem dados pessoais

    class Meta:
        ordering = ["-started_at"]

    @property
    def duration(self):
        if self.finished_at:
            return (self.finished_at - self.started_at).total_seconds()
        return None


class SyncCheckpoint(models.Model):
    source = models.CharField(max_length=20, default="sisprinter")
    entity = models.CharField(max_length=20)
    cursor = models.CharField(max_length=120, blank=True)
    last_success_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "entity"], name="uniq_checkpoint")]


class IntegrationBatch(models.Model):
    """Lote enviado pelo conector local. batch_id + checksum garantem idempotência."""

    class Status(models.TextChoices):
        RECEIVED = "received", "Recebido"
        PROCESSED = "processed", "Processado"
        REJECTED = "rejected", "Rejeitado"

    source = models.CharField(max_length=20, default="sisprinter")
    batch_id = models.CharField(max_length=80)
    entity = models.CharField(max_length=20)
    checksum = models.CharField(max_length=64)
    item_count = models.PositiveIntegerField(default=0)
    received_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RECEIVED)
    run = models.ForeignKey(IntegrationRun, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-received_at"]
        constraints = [models.UniqueConstraint(fields=["source", "batch_id"], name="uniq_batch")]
