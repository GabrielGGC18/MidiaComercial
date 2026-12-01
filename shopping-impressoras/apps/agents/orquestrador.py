"""Orquestrador: papel do usuário, ferramentas por papel, validação, mascaramento, auditoria,
memória curta e fallback offline (estrutura idêntica ao agente do MidiaComercial).

Fluxo: entrada → mascara → (provedor escolhe ferramenta → valida → executa → audita)* → resposta.
As pausas para uma pessoa confirmar são PropostaAgente pendentes no banco.
"""
from __future__ import annotations

import logging
import time

from django.conf import settings
from django.utils import timezone

from .ferramentas import Contexto, obter, validar_args
from .models import ChamadaFerramenta, PropostaAgente, SessaoAgente
from .papeis import papel_do_usuario
from .privacidade import mascarar, restaurar
from .provedores.offline import ProvedorOffline

log = logging.getLogger(__name__)

ROTULO_PASSO = {
    "relatorio_vendas": "Leu o relatório de vendas", "mais_vendidos": "Ranqueou os mais vendidos",
    "link_relatorio": "Gerou link de relatório", "buscar_estoque": "Consultou o estoque",
    "estoque_baixo": "Listou estoque baixo", "situacao_pedidos": "Consultou pedidos",
    "propor_confirmar_pedido": "Preparou confirmação de pedido", "propor_cancelar_pedido": "Preparou cancelamento",
    "planos_aluguel": "Leu os planos de aluguel", "propostas_aluguel": "Leu interessados em aluguel",
    "propor_status_aluguel": "Preparou atualização de aluguel", "status_integracao": "Verificou a integração",
    "propor_sincronizacao": "Preparou sincronização",
}


class SessaoInvalida(Exception):
    pass


def janela_llm(historico: list[dict]) -> list[dict]:
    """Últimas N falas (número par: sempre começa no usuário), só role+content."""
    n = settings.AGENT["HISTORY"]
    n -= n % 2
    return [{"role": m["role"], "content": m["content"]} for m in historico[-n:] if isinstance(m.get("content"), str)] if n else []


def _claude():
    from .provedores.claude import ProvedorClaude
    return ProvedorClaude()


# AGENT_PROVIDER → fábrica. Provedor novo = uma classe em provedores/ + uma linha aqui.
FABRICAS = {"claude": _claude, "anthropic": _claude}


def escolher_provedor():
    nome = settings.AGENT["PROVIDER"]
    if nome == "offline":
        return ProvedorOffline()
    fabrica = FABRICAS.get(nome)
    if fabrica is None:
        log.warning("AGENT_PROVIDER=%r desconhecido; usando offline.", nome)
        return ProvedorOffline()
    try:
        return fabrica()
    except Exception as exc:  # noqa: BLE001
        log.warning("Provedor %s indisponível (%s); usando offline.", nome, exc)
        return ProvedorOffline()


def _sessao(usuario, sessao_id) -> SessaoAgente:
    if not sessao_id:
        return SessaoAgente.objects.create(usuario=usuario)
    s = SessaoAgente.objects.filter(pk=sessao_id, usuario=usuario).first()
    if s is None:
        raise SessaoInvalida("Conversa não encontrada.")
    return s


def processar(*, usuario, texto: str, sessao_id=None, papel: str | None = None) -> dict:
    t0 = time.monotonic()
    texto = (texto or "").strip()[:1000]
    papel = papel if papel is not None else papel_do_usuario(usuario)
    provedor = escolher_provedor()
    sessao = _sessao(usuario, sessao_id)
    ctx = Contexto(usuario=usuario, papel=papel, sessao=sessao)
    mascarado, mapa = mascarar(texto)
    passos = {"n": 0}
    nomes: list[str] = []

    def chamar(nome: str, args: dict):
        passos["n"] += 1
        if passos["n"] > settings.AGENT["MAX_STEPS"]:
            raise RuntimeError("Limite de passos do agente atingido.")
        f = obter(nome, papel)  # barra ferramenta acima do papel
        nomes.append(nome)
        t1, ok, resumo = time.monotonic(), True, ""
        try:
            limpos = validar_args(f, args)
            saida = f.funcao(ctx, **restaurar(limpos, mapa))
            resumo = str(saida)[:300]
            return saida
        except Exception as exc:
            ok, resumo = False, str(exc)[:300]
            raise
        finally:
            ChamadaFerramenta.objects.create(
                sessao=sessao, usuario=usuario, ferramenta=nome, entrada=args,  # mascarada
                saida_resumo=mascarar(resumo)[0], ok=ok, duracao_ms=int((time.monotonic() - t1) * 1000))

    fallback = ""
    try:
        resposta = provedor.executar(ctx, mascarado, chamar, janela_llm(sessao.historico))
    except Exception as exc:  # noqa: BLE001
        if provedor.nome == "offline":
            raise
        log.warning("Falha no provedor %s (%s); refazendo offline.", provedor.nome, exc)
        fallback = f"{type(exc).__name__}: {exc}"[:200]
        PropostaAgente.objects.filter(id__in=[p.id for p in ctx.propostas], status="pendente").delete()
        ctx.propostas.clear()
        passos["n"] = 0
        nomes.clear()
        uso = provedor.uso
        provedor = ProvedorOffline()
        provedor.uso = uso
        resposta = provedor.executar(ctx, mascarado, chamar, [])

    agora = timezone.now().isoformat()
    hist = [*sessao.historico,
            {"role": "user", "content": mascarado, "em": agora},
            {"role": "assistant", "content": resposta or "-", "em": agora,
             "propostas": [p.id for p in ctx.propostas], "passos": nomes}]
    g = settings.AGENT["HISTORY_STORED"]
    sessao.historico = hist[-(g - g % 2):]
    sessao.provedor = provedor.nome
    sessao.modelo = getattr(provedor, "modelo", "") or sessao.modelo
    sessao.turnos += 1
    sessao.passos += passos["n"]
    sessao.tokens_entrada += provedor.uso.tokens_entrada
    sessao.tokens_saida += provedor.uso.tokens_saida
    sessao.duracao_ms += int((time.monotonic() - t0) * 1000)
    sessao.fallback = fallback
    sessao.save()
    return {"sessao_id": sessao.id, "provedor": sessao.provedor, "resposta": restaurar(resposta, mapa),
            "propostas": list(ctx.propostas), "passos": [ROTULO_PASSO.get(n, n) for n in nomes]}
