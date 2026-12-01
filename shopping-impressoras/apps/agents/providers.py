"""Provedores do agente.

- offline: roteamento determinístico por intenção (funciona sem chave, ideal para demo e testes).
- anthropic: Claude com tool use; o modelo só enxerga as ferramentas permitidas ao usuário.
"""
import json
import re
import unicodedata

from django.conf import settings

from . import tools as T

SYSTEM = (
    "Você é o assistente comercial do Shopping das Impressoras. Responda em português, de forma objetiva. "
    "Use SOMENTE as ferramentas para obter números; nunca invente valores. Sempre informe a data de referência "
    "(as_of) dos dados. Se os dados forem simulados (simulated_data), avise. Você não executa ações de escrita: "
    "para confirmar/cancelar pedidos, oriente o funcionário a usar o painel."
)


def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()


def _days(text: str, default=30) -> int:
    t = _norm(text)
    m = re.search(r"(\d{1,3})\s*(dias|dia)", t)
    if m:
        return int(m.group(1))
    if "hoje" in t:
        return 1
    if "semana" in t:
        return 7
    if "ano" in t:
        return 365
    if "trimestre" in t:
        return 90
    return default


def offline_answer(text: str, user) -> tuple[str, list]:
    t = _norm(text)
    calls = []

    def run(name, **kw):
        res = T.call(name, user, **kw)
        calls.append({"tool": name, "input": kw, "output": res})
        return res

    if any(k in t for k in ("integracao", "sisprinter", "sincroniz", "erp")):
        r = run("get_integration_status")
        if "error" in r:
            return r["error"], calls
        lines = [f"Integração via **{r['adapter']}**" + (" (dados simulados)" if r["simulated_data"] else "") + "."]
        for k, v in r["entities"].items():
            lines.append(f"- {k}: último status `{v['last_status']}`, há {v['age_minutes']} min")
        lines.append("Estoque " + ("atualizado ✅" if r["stock_fresh"] else "desatualizado ⚠️ — checkout pode ficar restrito."))
        return "\n".join(lines) + f"\n\n_Referência: {r['as_of']}_", calls

    if any(k in t for k in ("estoque baixo", "acabando", "esgot", "repor", "reposicao")):
        r = run("get_low_stock_products")
        if "error" in r:
            return r["error"], calls
        if not r["items"]:
            return "Nenhum produto com estoque baixo agora. 👍", calls
        body = "\n".join(f"- **{i['name']}** ({i['sku']}): {i['status']}" for i in r["items"][:12])
        return f"Produtos que precisam de atenção:\n{body}\n\n_Referência: {r['as_of']}_", calls

    if any(k in t for k in ("pedido", "pedidos")):
        m = re.search(r"\b(si[0-9a-f]{8})\b", t)
        r = run("get_order_status", number=m.group(1) if m else "")
        if "error" in r:
            return r["error"], calls
        if not r["orders"]:
            return "Não há pedidos pendentes. 🎉" if not m else "Pedido não encontrado.", calls
        body = "\n".join(f"- **{o['number']}** — {o['status']} — {o['total']}" for o in r["orders"])
        return f"{body}\n\nConfirme ou cancele pelo painel em **Pedidos**.", calls

    if any(k in t for k in ("mais vend", "top", "campeo", "ranking")):
        d = _days(text)
        r = run("get_top_products", days=d, limit=5)
        if "error" in r:
            return r["error"], calls
        body = "\n".join(f"{n}. **{i['name']}** — {i['revenue']} ({i['qty']:g} un.)" for n, i in enumerate(r["items"], 1))
        return f"Mais vendidos nos últimos {d} dias:\n{body}\n\n_Referência: {r['as_of']}_", calls

    if any(k in t for k in ("relatorio", "exportar", "planilha", "csv", "excel", "xlsx")):
        fmt = "xlsx" if any(k in t for k in ("excel", "xlsx", "planilha")) else "csv"
        r = run("generate_report_link", days=_days(text), format=fmt)
        if "error" in r:
            return r["error"], calls
        return f"Relatório pronto: [baixar {fmt.upper()}]({r['url']})", calls

    if any(k in t for k in ("faturamento", "vendas", "vendemos", "ticket", "receita", "vendeu")):
        d = _days(text)
        r = run("get_sales_report", days=d)
        if "error" in r:
            return r["error"], calls
        chg = r["revenue_change_pct"]
        trend = "" if chg is None else f" ({'+' if chg >= 0 else ''}{chg}% vs. período anterior)"
        return (f"Nos últimos **{d} dias**: faturamento de **{r['revenue']}**{trend}, {r['sales']} vendas, "
                f"ticket médio de {r['avg_ticket']} e {r['canceled']} cancelamento(s).\n\n_Referência: {r['as_of']}_"), calls

    if any(k in t for k in ("estoque", "tem ", "disponivel", "quantos", "quanto tem")):
        q = re.sub(r"(quanto|quantos|tem|temos|estoque|de|do|da|disponivel|ha|no|na|\?)", " ", t).strip() or text
        r = run("get_inventory", query=q)
        if "error" in r:
            return r["error"], calls
        if not r["items"]:
            return f"Não encontrei produtos para “{q.strip()}”.", calls
        body = "\n".join(f"- **{i['name']}** ({i['sku']}): {i['status']}"
                         + (f" — {i['available']:g} disp." if i["available"] is not None else "") for i in r["items"])
        return f"{body}\n\n_Referência: {r['as_of']}_", calls

    return ("Posso ajudar com: **faturamento** (“vendas dos últimos 7 dias”), **mais vendidos**, "
            "**estoque** de um produto (“tem toner 58A?”), **estoque baixo**, **pedidos pendentes**, "
            "**status da integração** e **relatórios** em CSV/Excel."), calls


def anthropic_answer(text: str, user, history: list[dict]) -> tuple[str, list]:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.AGENT["ANTHROPIC_API_KEY"])
    available = T.tools_for(user)
    messages = [*history, {"role": "user", "content": text}]
    calls = []
    for _ in range(6):
        resp = client.messages.create(
            model=settings.AGENT["MODEL"], max_tokens=1200, system=SYSTEM,
            tools=[t.to_anthropic() for t in available], messages=messages,
        )
        if resp.stop_reason != "tool_use":
            return "".join(b.text for b in resp.content if b.type == "text"), calls
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for b in resp.content:
            if b.type == "tool_use":
                out = T.call(b.name, user, **(b.input or {}))
                calls.append({"tool": b.name, "input": b.input, "output": out})
                results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out, default=str)})
        messages.append({"role": "user", "content": results})
    return "Não consegui concluir a consulta. Tente reformular.", calls


def answer(text: str, user, history: list[dict] | None = None) -> tuple[str, list]:
    if settings.AGENT["PROVIDER"] == "anthropic" and settings.AGENT["ANTHROPIC_API_KEY"]:
        try:
            return anthropic_answer(text, user, history or [])
        except Exception:  # noqa: BLE001 — cai para o modo offline sem expor detalhes
            pass
    return offline_answer(text, user)
