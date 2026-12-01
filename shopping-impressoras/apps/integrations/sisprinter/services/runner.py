"""Execução padronizada: lock contra concorrência, IntegrationRun, contagens e erros sem segredos."""
import logging
from contextlib import contextmanager
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.integrations.models import IntegrationRun

log = logging.getLogger("integrations")
STALE_AFTER = timedelta(minutes=30)


class RunContext:
    def __init__(self, run: IntegrationRun):
        self.run = run
        self.counts = {"read": 0, "created": 0, "updated": 0, "unchanged": 0, "rejected": 0}
        self.rejections: list[dict] = []

    def reject(self, ref: str, error: str):
        self.counts["rejected"] += 1
        if len(self.rejections) < 200:
            self.rejections.append({"ref": str(ref)[:80], "error": str(error)[:300]})


class AlreadyRunning(Exception):
    pass


@contextmanager
def integration_run(entity: str, adapter_name: str, trigger: str = "manual"):
    with transaction.atomic():
        busy = IntegrationRun.objects.select_for_update().filter(
            entity=entity, status=IntegrationRun.Status.RUNNING, started_at__gte=timezone.now() - STALE_AFTER
        )
        if busy.exists():
            IntegrationRun.objects.create(
                entity=entity, adapter=adapter_name, trigger=trigger,
                status=IntegrationRun.Status.SKIPPED, finished_at=timezone.now(),
            )
            raise AlreadyRunning(entity)
        run = IntegrationRun.objects.create(entity=entity, adapter=adapter_name, trigger=trigger)
    ctx = RunContext(run)
    try:
        yield ctx
    except Exception as exc:
        run.status = IntegrationRun.Status.FAILED
        run.error_summary = f"{exc.__class__.__name__}: {exc}"[:1000]
        log.exception("Sincronização %s falhou", entity)
        raise
    else:
        run.status = IntegrationRun.Status.PARTIAL if ctx.counts["rejected"] else IntegrationRun.Status.SUCCESS
    finally:
        run.counts = ctx.counts
        run.rejections = ctx.rejections
        run.finished_at = timezone.now()
        run.save()
