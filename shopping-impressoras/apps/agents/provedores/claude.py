"""Provedor Claude (opcional): tool use com as MESMAS ferramentas do offline.

Liga com AGENT_PROVIDER=claude e ANTHROPIC_API_KEY. Recebe só texto mascarado.
SDK oficial direto, sem LangChain: o laço cabe em ~40 linhas e o estado já vive no Django.
Qualquer falha → o orquestrador refaz no offline.
"""
from __future__ import annotations

import json

from django.conf import settings

from ..ferramentas import ArgumentoInvalido, FerramentaNegada, disponiveis
from ..privacidade import ocultar
from . import Uso
from .prompts import SISTEMA, contexto


class ProvedorClaude:
    nome = "claude"

    def __init__(self):
        import anthropic

        cfg = settings.AGENT
        if not cfg["ANTHROPIC_API_KEY"]:
            raise RuntimeError("Configure ANTHROPIC_API_KEY.")
        self.modelo = cfg["MODEL"]
        self.uso = Uso()
        self.cliente = anthropic.Anthropic(api_key=cfg["ANTHROPIC_API_KEY"], timeout=cfg["TIMEOUT"], max_retries=1)

    def _contar(self, r):
        u = getattr(r, "usage", None)
        if u:
            self.uso.tokens_entrada += (u.input_tokens or 0) + (getattr(u, "cache_read_input_tokens", 0) or 0)
            self.uso.tokens_saida += u.output_tokens or 0

    def executar(self, ctx, texto, chamar, historico=None) -> str:
        ferramentas = [{"name": f.nome, "description": f.descricao, "input_schema": f.parametros} for f in disponiveis(ctx.papel)]
        if ferramentas:
            ferramentas[-1] = {**ferramentas[-1], "cache_control": {"type": "ephemeral"}}
        sistema = [{"type": "text", "text": SISTEMA, "cache_control": {"type": "ephemeral"}},
                   {"type": "text", "text": contexto(ctx)}]
        mensagens = [*(historico or []), {"role": "user", "content": texto}]
        for _ in range(settings.AGENT["MAX_STEPS"]):
            r = self.cliente.messages.create(model=self.modelo, max_tokens=settings.AGENT["MAX_TOKENS"],
                                             system=sistema, tools=ferramentas, messages=mensagens)
            self._contar(r)
            if r.stop_reason == "refusal":
                raise RuntimeError("O modelo recusou a mensagem.")
            if r.stop_reason != "tool_use":
                final = "".join(b.text for b in r.content if b.type == "text").strip()
                if final:
                    return final
                raise RuntimeError(f"Resposta vazia ({r.stop_reason}).")
            mensagens.append({"role": "assistant", "content": r.content})
            resultados = []
            for b in r.content:
                if b.type != "tool_use":
                    continue
                try:
                    conteudo, erro = json.dumps(chamar(b.name, dict(b.input)), default=str, ensure_ascii=False), False
                except (ArgumentoInvalido, FerramentaNegada) as exc:
                    conteudo, erro = str(exc), True
                resultados.append({"type": "tool_result", "tool_use_id": b.id, "content": ocultar(conteudo)[:4000], "is_error": erro})
            mensagens.append({"role": "user", "content": resultados})
        return "Preparei o que consegui; revise as propostas abaixo."
