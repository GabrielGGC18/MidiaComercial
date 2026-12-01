from apps.dashboard import services as dash

from . import ferramenta
from ._util import agora, brl

DIAS = {"type": "integer", "minimum": 1, "maximum": 365, "description": "Período em dias até hoje"}


@ferramenta("relatorio_vendas", "Faturamento, nº de vendas, ticket médio, cancelamentos e variação vs. período anterior.",
            "gerente", {"type": "object", "properties": {"dias": DIAS}})
def relatorio_vendas(ctx, dias: int = 30):
    s = dash.compare(int(dias))
    return {
        "as_of": agora(), "dias": dias, "faturamento": brl(s["revenue"]), "vendas": s["count"],
        "ticket_medio": brl(s["avg_ticket"]), "cancelamentos": s["canceled"],
        "variacao_pct": None if s["revenue_delta"] is None else round(s["revenue_delta"], 1),
        "por_canal": {k: brl(v["revenue"]) for k, v in s["by_channel"].items()},
    }


@ferramenta("mais_vendidos", "Produtos mais vendidos por faturamento no período.", "gerente",
            {"type": "object", "properties": {"dias": DIAS, "limite": {"type": "integer", "minimum": 1, "maximum": 25}}})
def mais_vendidos(ctx, dias: int = 30, limite: int = 5):
    ini, fim = dash.period(int(dias))
    return {"as_of": agora(), "dias": dias, "itens": [
        {"sku": r["product__sku"], "nome": r["description"], "qtd": float(r["qty"]), "faturamento": brl(r["revenue"])}
        for r in dash.top_products(ini, fim, int(limite))]}


@ferramenta("link_relatorio", "Gera link de exportação do relatório de vendas (CSV ou Excel).", "gerente",
            {"type": "object", "properties": {"dias": DIAS, "formato": {"type": "string", "enum": ["csv", "xlsx"]}}})
def link_relatorio(ctx, dias: int = 30, formato: str = "csv"):
    return {"as_of": agora(), "url": f"/painel/relatorios/vendas.{formato}?dias={int(dias)}"}
