from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import IntegrationBatch, IntegrationRun, SyncCheckpoint
from .sisprinter.adapters import get_adapter
from .sisprinter.exceptions import IntegrationError


def integration_status(check_adapter: bool = True) -> dict:
    cfg = settings.SISPRINTER
    entities = {}
    for e in ("products", "inventory", "sales"):
        last = IntegrationRun.objects.filter(entity=e).exclude(status="skipped").first()
        ok = IntegrationRun.objects.filter(entity=e, status__in=["success", "partial"]).first()
        cp = SyncCheckpoint.objects.filter(entity=e).first()
        age = (timezone.now() - ok.finished_at).total_seconds() if ok and ok.finished_at else None
        entities[e] = {"last_run": last, "last_success": ok, "checkpoint": cp, "age_seconds": age}
    adapter_health = {"ok": None, "adapter": cfg["ADAPTER"]}
    if check_adapter:
        try:
            adapter_health = get_adapter().health()
        except IntegrationError as exc:
            adapter_health = {"ok": False, "adapter": cfg["ADAPTER"], "detail": str(exc)}
    inv_age = entities["inventory"]["age_seconds"]
    stock_ok = inv_age is not None and inv_age <= cfg["STOCK_MAX_AGE_SECONDS"]
    return {
        "adapter": cfg["ADAPTER"],
        "is_mock": cfg["ADAPTER"] == "mock",
        "write_enabled": cfg["WRITE_ENABLED"],
        "stock_max_age": cfg["STOCK_MAX_AGE_SECONDS"],
        "stock_fresh": stock_ok,
        "health": adapter_health,
        "entities": entities,
        "recent_batches": list(IntegrationBatch.objects.all()[:5]),
        "failures_24h": IntegrationRun.objects.filter(
            status="failed", started_at__gte=timezone.now() - timedelta(hours=24)
        ).count(),
    }
