"""Papéis do agente. Cada ferramenta declara o papel mínimo; o orquestrador barra o resto.

Papel vem do usuário Django: superusuário → admin; grupo "Gerência" → gerente;
grupo "Atendimento" → atendente; qualquer outro → sem papel (nenhuma ferramenta).
"""

HIERARQUIA = {"": 0, "atendente": 1, "gerente": 2, "admin": 3}


def papel_do_usuario(user) -> str:
    if not (user and user.is_authenticated):
        return ""
    if user.is_superuser:
        return "admin"
    grupos = set(user.groups.values_list("name", flat=True))
    if "Gerência" in grupos:
        return "gerente"
    if "Atendimento" in grupos:
        return "atendente"
    return ""


def pode(papel: str, minimo: str) -> bool:
    return HIERARQUIA.get(papel or "", 0) >= HIERARQUIA[minimo]
