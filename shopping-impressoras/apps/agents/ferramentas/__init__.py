"""Registro de ferramentas do agente (mesma estrutura do agente do MidiaComercial).

Regras:
- Ferramenta recebe Contexto (usuário/papel/sessão) e chama SERVIÇOS do Django — nunca SQL livre
  e nunca o Firebird do ERP direto.
- Leitura devolve dados com `as_of` (data de referência).
- "Escrita" só cria PropostaAgente pendente; quem executa é services.confirmar(), após uma pessoa.
- Cada ferramenta declara papel_minimo e um JSON Schema (usado pelo provedor Claude e validado aqui).
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ..papeis import HIERARQUIA


@dataclass
class Contexto:
    usuario: object
    papel: str
    sessao: object | None = None
    propostas: list = field(default_factory=list)  # PropostaAgente criadas nesta mensagem


@dataclass(frozen=True)
class Ferramenta:
    nome: str
    descricao: str
    papel_minimo: str
    parametros: dict
    funcao: Callable
    escreve: bool = False  # True = só cria proposta


REGISTRO: dict[str, Ferramenta] = {}


def ferramenta(nome: str, descricao: str, papel_minimo: str, parametros: dict | None = None, escreve: bool = False):
    def deco(fn):
        REGISTRO[nome] = Ferramenta(nome, descricao, papel_minimo,
                                    parametros or {"type": "object", "properties": {}}, fn, escreve)
        return fn
    return deco


def disponiveis(papel: str | None) -> list[Ferramenta]:
    nivel = HIERARQUIA.get(papel or "", 0)
    return [f for f in REGISTRO.values() if nivel >= HIERARQUIA[f.papel_minimo]]


class FerramentaNegada(Exception):
    pass


class ArgumentoInvalido(ValueError):
    """Volta ao LLM como erro da ferramenta, para ele corrigir a chamada."""


_TIPOS = {"string": str, "integer": int, "number": (int, float), "boolean": bool,
          "array": list, "object": dict, "null": type(None)}


def _flat(t):
    return t if isinstance(t, tuple) else (t,)


def validar_args(f: Ferramenta, args: dict) -> dict:
    """Confere a chamada contra o JSON Schema: descarta chave desconhecida, exige obrigatórias,
    checa tipo, enum e mínimo/máximo."""
    props = f.parametros.get("properties", {})
    faltando = [k for k in f.parametros.get("required", []) if args.get(k) is None]
    if faltando:
        raise ArgumentoInvalido(f"{f.nome}: faltou {', '.join(faltando)}.")
    limpos = {}
    for k, v in (args or {}).items():
        regra = props.get(k)
        if regra is None or v is None:
            continue
        tipos = regra.get("type", [])
        tipos = [tipos] if isinstance(tipos, str) else tipos
        aceitos = tuple(t for nome in tipos for t in _flat(_TIPOS.get(nome, object)))
        if tipos and (not isinstance(v, aceitos) or (isinstance(v, bool) and "boolean" not in tipos)):
            raise ArgumentoInvalido(f"{f.nome}: {k} deveria ser {'/'.join(tipos)}.")
        if "enum" in regra and v not in regra["enum"]:
            raise ArgumentoInvalido(f"{f.nome}: {k}={v!r} inválido. Use: {', '.join(map(str, regra['enum']))}.")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if "minimum" in regra and v < regra["minimum"] or "maximum" in regra and v > regra["maximum"]:
                raise ArgumentoInvalido(f"{f.nome}: {k} fora do intervalo permitido.")
        limpos[k] = v
    return limpos


def obter(nome: str, papel: str | None) -> Ferramenta:
    f = REGISTRO.get(nome)
    if f is None:
        raise FerramentaNegada(f"Ferramenta desconhecida: {nome}")
    if HIERARQUIA.get(papel or "", 0) < HIERARQUIA[f.papel_minimo]:
        raise FerramentaNegada(f"Seu papel não permite usar {nome}.")
    return f


from . import aluguel, estoque, integracao, pedidos, vendas  # noqa: E402,F401  registra
