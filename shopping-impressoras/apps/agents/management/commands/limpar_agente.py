from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.agents.models import ChamadaFerramenta, SessaoAgente


class Command(BaseCommand):
    help = "Apaga conversas e auditoria do agente mais antigas que AGENT_RETENTION_DAYS (LGPD)."

    def handle(self, *a, **kw):
        limite = timezone.now() - timedelta(days=settings.AGENT["RETENTION_DAYS"])
        c = ChamadaFerramenta.objects.filter(criado_em__lt=limite).delete()[0]
        s = SessaoAgente.objects.filter(atualizado_em__lt=limite).delete()[0]
        self.stdout.write(f"Removidos: {s} sessões, {c} chamadas.")
