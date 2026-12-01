from decimal import Decimal

from django.utils import timezone


def brl(v) -> str:
    return f"R$ {Decimal(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def agora() -> str:
    return timezone.localtime().isoformat(timespec="minutes")


def propor(ctx, tipo, resumo, dados, motivos=(), incertos=()):
    """Única forma de uma ferramenta 'escrever': cria proposta pendente."""
    from ..models import PropostaAgente

    p = PropostaAgente.objects.create(
        sessao=ctx.sessao, criado_por=ctx.usuario if getattr(ctx.usuario, "pk", None) else None,
        tipo=tipo, resumo=resumo[:200], dados=dados, motivos=list(motivos), campos_incertos=list(incertos),
    )
    ctx.propostas.append(p)
    return {"ok": True, "proposta_id": p.id, "resumo": p.resumo, "aviso": "Aguardando confirmação de uma pessoa no painel."}
