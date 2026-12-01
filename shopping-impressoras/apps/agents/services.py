"""Única porta de escrita do agente: confirmar() usa os MESMOS serviços que as telas do painel."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.catalog.models import RentalLead
from apps.orders.models import Order
from apps.orders.services import CheckoutError, cancel_order, confirm_order

from .models import PropostaAgente
from .papeis import papel_do_usuario, pode

# tipo → (papel mínimo para confirmar, permissão Django exigida)
REGRAS = {
    "conf_pedido": ("atendente", "orders.change_order"),
    "canc_pedido": ("atendente", "orders.change_order"),
    "lead_aluguel": ("gerente", "catalog.change_rentallead"),
    "sincronizar": ("gerente", "integrations.add_integrationrun"),
}


class PropostaErro(Exception):
    pass


@transaction.atomic
def confirmar(*, usuario, proposta: PropostaAgente) -> PropostaAgente:
    p = PropostaAgente.objects.select_for_update().get(pk=proposta.pk)  # evita confirmação dupla
    if p.status != PropostaAgente.Status.PENDENTE:
        raise PropostaErro("Essa proposta já foi decidida.")
    minimo, perm = REGRAS[p.tipo]
    if not (pode(papel_do_usuario(usuario), minimo) and usuario.has_perm(perm)):
        raise PropostaErro("Seu papel não permite confirmar essa proposta.")
    d = p.dados
    try:
        if p.tipo == "conf_pedido":
            o = confirm_order(Order.objects.get(pk=d["pedido_id"]), d["ref_erp"], usuario)
            p.resultado = f"Pedido {o.number}: {o.get_status_display()}"
        elif p.tipo == "canc_pedido":
            o = cancel_order(Order.objects.get(pk=d["pedido_id"]))
            p.resultado = f"Pedido {o.number} cancelado"
        elif p.tipo == "lead_aluguel":
            RentalLead.objects.filter(pk=d["lead_id"]).update(status=d["status"])
            p.resultado = "Situação atualizada"
        elif p.tipo == "sincronizar":
            from apps.integrations.sisprinter.services import ENTITIES, run_sync
            runs = [run_sync(e, trigger="agente") for e in (ENTITIES if d["entidade"] == "all" else [d["entidade"]])]
            p.resultado = ", ".join(f"{r.entity}: {r.status}" for r in runs)
    except (CheckoutError, Order.DoesNotExist) as exc:
        raise PropostaErro(str(exc)) from exc
    p.status, p.decidido_por, p.decidido_em = PropostaAgente.Status.CONFIRMADA, usuario, timezone.now()
    p.save()
    return p


def rejeitar(*, usuario, proposta: PropostaAgente) -> PropostaAgente:
    n = PropostaAgente.objects.filter(pk=proposta.pk, status=PropostaAgente.Status.PENDENTE).update(
        status=PropostaAgente.Status.REJEITADA, decidido_por=usuario, decidido_em=timezone.now())
    if not n:
        raise PropostaErro("Essa proposta já foi decidida.")
    proposta.refresh_from_db()
    return proposta
