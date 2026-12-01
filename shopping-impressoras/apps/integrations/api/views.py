import hashlib
import json

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from pydantic import BaseModel, Field, ValidationError
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from ..health import integration_status
from ..models import IntegrationBatch, IntegrationRun
from ..sisprinter.services import ENTITIES, run_sync
from ..sisprinter.services.runner import AlreadyRunning
from ..sisprinter.services.sync_inventory import sync_inventory
from ..sisprinter.services.sync_products import sync_products
from ..sisprinter.services.sync_sales import sync_sales
from .auth import IsConnector, IsStaffNotConnector


class RunSerializer(serializers.ModelSerializer):
    class Meta:
        model = IntegrationRun
        fields = ["id", "entity", "adapter", "trigger", "status", "started_at", "finished_at", "counts", "error_summary"]


class StatusView(APIView):
    permission_classes = [IsStaffNotConnector]

    def get(self, request):
        st = integration_status()
        return Response({
            "adapter": st["adapter"], "is_mock": st["is_mock"], "write_enabled": st["write_enabled"],
            "stock_fresh": st["stock_fresh"], "health": st["health"], "failures_24h": st["failures_24h"],
            "entities": {k: {"age_seconds": v["age_seconds"],
                             "last_run": RunSerializer(v["last_run"]).data if v["last_run"] else None}
                         for k, v in st["entities"].items()},
        })


class RunsView(APIView):
    permission_classes = [IsStaffNotConnector]

    def get(self, request):
        qs = IntegrationRun.objects.all()
        if e := request.query_params.get("entity"):
            qs = qs.filter(entity=e)
        return Response(RunSerializer(qs[:100], many=True).data)


class SyncView(APIView):
    permission_classes = [IsStaffNotConnector]

    def post(self, request):
        if not request.user.has_perm("integrations.add_integrationrun"):
            return Response({"detail": "Sem permissão."}, status=403)
        entity = request.data.get("entity", "all")
        targets = ENTITIES if entity == "all" else [entity]
        if any(t not in ENTITIES for t in targets):
            return Response({"detail": "Entidade inválida."}, status=400)
        out = []
        for t in targets:
            try:
                out.append(RunSerializer(run_sync(t, trigger="api")).data)
            except AlreadyRunning:
                out.append({"entity": t, "status": "skipped"})
            except Exception as exc:  # noqa: BLE001
                out.append({"entity": t, "status": "failed", "error": exc.__class__.__name__})
        return Response(out)


class BatchIn(BaseModel):
    batch_id: str = Field(min_length=8, max_length=80)
    entity: str
    items: list[dict]


class BatchIngestView(APIView):
    """Recebe lotes do conector local (seção 4.2). Reenvio do mesmo batch_id é idempotente."""

    authentication_classes = []  # definido abaixo para aceitar só o token do conector
    permission_classes = [IsConnector]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "connector"

    def get_authenticators(self):
        from .auth import ConnectorTokenAuthentication

        return [ConnectorTokenAuthentication()]

    def post(self, request):
        try:
            batch = BatchIn.model_validate(request.data)
        except ValidationError as exc:
            return Response({"detail": "Lote inválido", "errors": exc.errors(include_input=False)}, status=400)
        if batch.entity not in ENTITIES:
            return Response({"detail": "Entidade inválida."}, status=400)
        if len(batch.items) > settings.SISPRINTER["MAX_BATCH_ITEMS"]:
            return Response({"detail": "Lote acima do tamanho máximo."}, status=413)
        checksum = hashlib.sha256(json.dumps(batch.items, sort_keys=True, default=str).encode()).hexdigest()
        existing = IntegrationBatch.objects.filter(source="sisprinter", batch_id=batch.batch_id).first()
        if existing:
            if existing.checksum != checksum:
                return Response({"detail": "batch_id reutilizado com conteúdo diferente."}, status=409)
            return Response({"batch_id": existing.batch_id, "status": existing.status, "duplicate": True})
        try:
            with transaction.atomic():
                rec = IntegrationBatch.objects.create(
                    batch_id=batch.batch_id, entity=batch.entity, checksum=checksum, item_count=len(batch.items)
                )
        except IntegrityError:
            return Response({"batch_id": batch.batch_id, "duplicate": True})
        fn = {"products": sync_products, "inventory": sync_inventory, "sales": sync_sales}[batch.entity]
        try:
            run = fn(None, company_id=settings.SISPRINTER["COMPANY_ID"], trigger="batch", records=batch.items)
        except AlreadyRunning:
            rec.delete()  # permite reenvio
            return Response({"detail": "Sincronização em andamento; reenvie."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        rec.run, rec.processed_at = run, timezone.now()
        rec.status = IntegrationBatch.Status.PROCESSED
        rec.save()
        return Response({"batch_id": rec.batch_id, "status": rec.status, "counts": run.counts}, status=201)
