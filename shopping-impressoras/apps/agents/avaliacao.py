"""Avaliação do agente com frases reais da loja, SEM gravar nada.

- offline: usa planejar() (só devolve as chamadas planejadas);
- claude: roda o provedor com um `chamar` falso que executa de verdade só ferramentas de LEITURA
  e apenas registra as que proporiam ações.
As frases ficam em tests/frases_loja.json; `python manage.py avaliar_agente` imprime a acurácia.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .ferramentas import ArgumentoInvalido, Contexto, obter, validar_args
from .provedores.offline import planejar

ARQUIVO = Path(__file__).parent / "tests" / "frases_loja.json"


def frases() -> list[dict]:
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))


def avaliar_offline(texto: str) -> dict:
    plano = planejar(Contexto(usuario=None, papel="admin"), texto)
    return {"ferramenta": plano[0][0], **plano[0][1]} if plano else {"ferramenta": None}


def avaliar_provedor(texto: str, provedor) -> dict:
    ctx = Contexto(usuario=None, papel="admin")
    decisoes: list[tuple[str, dict]] = []

    def chamar(nome, args):
        f = obter(nome, "admin")
        limpos = validar_args(f, args)
        decisoes.append((nome, limpos))
        if f.escreve:
            return {"ok": True, "proposta_id": 0, "resumo": "registrado na avaliação"}
        return f.funcao(ctx, **limpos)

    try:
        provedor.executar(ctx, texto, chamar, [])
    except ArgumentoInvalido:
        pass
    return {"ferramenta": decisoes[0][0], **decisoes[0][1]} if decisoes else {"ferramenta": None}


def relatorio(avaliar) -> dict:
    acertos, totais, erros, ok = Counter(), Counter(), [], 0
    lista = frases()
    for f in lista:
        obtido = avaliar(f["texto"])
        res = {c: obtido.get(c) == v for c, v in f["esperado"].items()}
        ok += all(res.values())
        for c, r in res.items():
            totais[c] += 1
            acertos[c] += r
            if not r:
                erros.append((f["texto"], c, f["esperado"][c], obtido.get(c)))
    return {"frases": len(lista), "frases_ok": ok, "campos": {c: (acertos[c], totais[c]) for c in totais}, "erros": erros}
