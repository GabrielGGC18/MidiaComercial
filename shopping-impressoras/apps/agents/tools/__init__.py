"""Ferramentas do agente comercial (seção 10).

Regras:
- Cada ferramenta chama SERVIÇOS do Django — nunca SQL livre, nunca o Firebird direto.
- Cada ferramenta declara a permissão mínima; o agente só vê o que o funcionário pode ver.
- Toda resposta inclui `as_of` (data de referência dos dados).
- Ferramentas de escrita (ex.: confirmar pedido) só PROPÕEM; quem executa é uma pessoa no painel.
"""
from dataclasses import dataclass, field
from typing import Any, Callable

REGISTRY: dict[str, "Tool"] = {}


@dataclass
class Tool:
    name: str
    description: str
    fn: Callable[..., dict]
    permission: str | None = None
    schema: dict = field(default_factory=lambda: {"type": "object", "properties": {}})

    def allowed(self, user) -> bool:
        return self.permission is None or user.has_perm(self.permission)

    def to_anthropic(self) -> dict:
        return {"name": self.name, "description": self.description, "input_schema": self.schema}


def tool(name: str, description: str, permission: str | None = None, schema: dict | None = None):
    def deco(fn):
        REGISTRY[name] = Tool(name, description, fn, permission, schema or {"type": "object", "properties": {}})
        return fn
    return deco


def tools_for(user) -> list[Tool]:
    return [t for t in REGISTRY.values() if t.allowed(user)]


def call(name: str, user, **kwargs: Any) -> dict:
    t = REGISTRY.get(name)
    if t is None:
        return {"error": f"Ferramenta desconhecida: {name}"}
    if not t.allowed(user):
        return {"error": "Sem permissão para esta consulta."}
    return t.fn(**kwargs)


from . import commerce  # noqa: E402,F401  (registra as ferramentas)
