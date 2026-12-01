"""Provedor offline: intérprete determinístico em português. É o padrão e funciona sem internet.

`planejar()` só decide as chamadas (usado também pela avaliação); `executar()` chama e redige.
"""
from __future__ import annotations

import re
import unicodedata

from . import Uso


def sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", (t or "").lower()) if not unicodedata.combining(c))


def dias(t: str, padrao: int = 30) -> int:
    n = sem_acento(t)
    if m := re.search(r"(\d{1,3})\s*dias?", n):
        return max(1, min(365, int(m.group(1))))
    for chave, v in (("hoje", 1), ("ontem", 2), ("semana", 7), ("quinzena", 15), ("mes", 30), ("trimestre", 90), ("ano", 365)):
        if re.search(rf"\b{chave}\b", n):
            return v
    return padrao


PEDIDO = re.compile(r"\b(si[0-9a-f]{8})\b")
REF_ERP = re.compile(r"\b(?:venda|ref(?:erencia)?|erp|sisprinter)\s*(?:n[ºo.]*\s*)?([a-z]?\d{3,})\b")
STOP = {"quanto", "quantos", "quantas", "tem", "temos", "ha", "estoque", "de", "do", "da", "no", "na", "disponivel",
        "disponiveis", "o", "a", "os", "as", "um", "uma", "voces", "ainda", "algum", "alguma", "preco", "qual", "e"}


def intencao(texto: str) -> str:
    n = sem_acento(texto)
    if re.search(r"\b(sincroniz\w*|atualiz\w* (os )?dados)\b", n) and re.search(r"\b(faz|rod|agora|forc|pode)", n):
        return "propor_sync"
    if any(k in n for k in ("integracao", "sisprinter", "sincroniz", "erp ")) or n.endswith(" erp"):
        return "integracao"
    if PEDIDO.search(n) and re.search(r"\bconfirm", n):
        return "confirmar"
    if PEDIDO.search(n) and re.search(r"\bcancel", n):
        return "cancelar"
    if "pedido" in n:
        return "pedidos"
    if any(k in n for k in ("alug", "locac", "franquia", "plano")):
        return "aluguel_leads" if any(k in n for k in ("interessad", "lead", "proposta")) else "aluguel"
    if any(k in n for k in ("estoque baixo", "acabando", "esgot", "repor", "reposic", "faltando")):
        return "estoque_baixo"
    if any(k in n for k in ("mais vend", "top ", "campeo", "ranking", "melhores produtos")):
        return "top"
    if any(k in n for k in ("relatorio", "exportar", "planilha", "csv", "excel", "xlsx")):
        return "relatorio"
    if any(k in n for k in ("fatur", "vendas", "vendemos", "vendeu", "ticket", "receita")):
        return "vendas"
    if any(k in n for k in ("estoque", "tem ", "temos", "disponivel", "quantos", "preco", "custa")):
        return "estoque"
    return "ajuda"


def planejar(ctx, texto: str) -> list[tuple[str, dict]]:
    n = sem_acento(texto)
    i = intencao(texto)
    if i == "propor_sync":
        return [("propor_sincronizacao", {"entidade": "all"})]
    if i == "integracao":
        return [("status_integracao", {})]
    if i in ("confirmar", "cancelar"):
        num = PEDIDO.search(n).group(1).upper()
        if i == "cancelar":
            return [("propor_cancelar_pedido", {"numero": num})]
        ref = REF_ERP.search(n)
        return [("propor_confirmar_pedido", {"numero": num, "ref_erp": ref.group(1).upper()})] if ref else [("situacao_pedidos", {"numero": num})]
    if i == "pedidos":
        m = PEDIDO.search(n)
        return [("situacao_pedidos", {"numero": m.group(1).upper()} if m else {})]
    if i == "aluguel":
        return [("planos_aluguel", {})]
    if i == "aluguel_leads":
        return [("propostas_aluguel", {})]
    if i == "estoque_baixo":
        return [("estoque_baixo", {})]
    if i == "top":
        return [("mais_vendidos", {"dias": dias(texto), "limite": 5})]
    if i == "relatorio":
        fmt = "xlsx" if any(k in n for k in ("excel", "xlsx", "planilha")) else "csv"
        return [("link_relatorio", {"dias": dias(texto), "formato": fmt})]
    if i == "vendas":
        return [("relatorio_vendas", {"dias": dias(texto)})]
    if i == "estoque":
        termos = [w for w in re.findall(r"[a-z0-9-]+", n) if w not in STOP and len(w) > 1]
        return [("buscar_estoque", {"busca": " ".join(termos) or texto})]
    return []


AJUDA = ("Posso ajudar com **faturamento** (“vendas dos últimos 7 dias”), **mais vendidos**, **estoque** de um "
         "produto (“tem toner 58A?”), **estoque baixo**, **pedidos** (inclusive propor confirmação: “confirmar "
         "SI1A2B3C4D com venda V000123”), **planos e interessados em aluguel**, **status da integração** e "
         "**relatórios** CSV/Excel.")


def redigir(nome: str, r: dict, args: dict) -> str:
    ref = f"\n\n_Referência: {r['as_of']}_" if r.get("as_of") else ""
    if nome.startswith("propor_"):
        return f"Preparei a ação: **{r['resumo']}**. Ela só acontece depois que alguém confirmar logo abaixo."
    if nome == "status_integracao":
        linhas = [f"Integração via **{r['adapter']}**" + (" (dados simulados)" if r["dados_simulados"] else "") + "."]
        linhas += [f"- {k}: `{v['ultimo_status']}`, há {v['idade_min']} min" for k, v in r["entidades"].items()]
        linhas.append("Estoque " + ("atualizado ✅" if r["estoque_atualizado"] else "desatualizado ⚠️ — o checkout fica restrito."))
        return "\n".join(linhas) + ref
    if nome == "estoque_baixo":
        if not r["itens"]:
            return "Nenhum produto com estoque baixo agora. 👍" + ref
        return "Precisam de atenção:\n" + "\n".join(f"- **{i['nome']}** ({i['sku']}): {i['situacao']}" for i in r["itens"][:12]) + ref
    if nome == "situacao_pedidos":
        if not r["pedidos"]:
            return ("Pedido não encontrado." if args.get("numero") else "Não há pedidos pendentes. 🎉")
        corpo = "\n".join(f"- **{p['numero']}** — {p['status']} — {p['total']}" for p in r["pedidos"])
        dica = "\n\nPara confirmar, diga: “confirmar <nº> com venda <nº do SisPrinter>”." if not args.get("numero") or "Aguardando" in corpo else ""
        return corpo + dica + ref
    if nome == "mais_vendidos":
        return f"Mais vendidos nos últimos {r['dias']} dias:\n" + "\n".join(
            f"{k}. **{i['nome']}** — {i['faturamento']} ({i['qtd']:g} un.)" for k, i in enumerate(r["itens"], 1)) + ref
    if nome == "link_relatorio":
        return f"Relatório pronto: [baixar {args.get('formato', 'csv').upper()}]({r['url']})"
    if nome == "relatorio_vendas":
        v = r["variacao_pct"]
        trend = "" if v is None else f" ({'+' if v >= 0 else ''}{v}% vs. período anterior)"
        return (f"Nos últimos **{r['dias']} dias**: faturamento de **{r['faturamento']}**{trend}, {r['vendas']} vendas, "
                f"ticket médio de {r['ticket_medio']} e {r['cancelamentos']} cancelamento(s).") + ref
    if nome == "buscar_estoque":
        if not r["itens"]:
            return f"Não encontrei produtos para “{args.get('busca')}”."
        return "\n".join(f"- **{i['nome']}** ({i['sku']}) — {i['preco']} — {i['situacao']}"
                         + (f", {i['disponivel']:g} disp." if i["disponivel"] is not None else "") for i in r["itens"]) + ref
    if nome == "planos_aluguel":
        return "Planos de aluguel:\n" + "\n".join(
            f"- **{p['nome']}** — {p['mensal']}/mês, {p['franquia']} pág., extra {p['pagina_extra']}" for p in r["planos"]) + ref
    if nome == "propostas_aluguel":
        return f"{r['total']} interessado(s):\n" + "\n".join(
            f"- #{i['id']} {i['empresa']} — {i['plano']} — {i['situacao']}" for i in r["itens"]) + ref
    return str(r)


class ProvedorOffline:
    nome = "offline"
    modelo = ""

    def __init__(self):
        self.uso = Uso()

    def executar(self, ctx, texto: str, chamar, historico=None) -> str:
        from ..ferramentas import ArgumentoInvalido, FerramentaNegada

        plano = planejar(ctx, texto)
        if not plano:
            return AJUDA
        partes = []
        for nome, args in plano:
            try:
                partes.append(redigir(nome, chamar(nome, args), args))
            except FerramentaNegada:
                partes.append("Você não tem permissão para essa consulta. Fale com a gerência.")
            except ArgumentoInvalido as exc:
                partes.append(str(exc).split(": ", 1)[-1])
        return "\n\n".join(partes)
