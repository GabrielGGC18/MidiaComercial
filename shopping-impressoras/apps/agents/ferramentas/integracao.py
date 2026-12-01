from apps.integrations.health import integration_status

from . import ferramenta
from ._util import agora, propor


@ferramenta("status_integracao", "Saúde da integração com o SisPrinter e idade dos dados.", "atendente")
def status_integracao(ctx):
    st = integration_status(check_adapter=False)
    return {"as_of": agora(), "adapter": st["adapter"], "dados_simulados": st["is_mock"], "estoque_atualizado": st["stock_fresh"],
            "falhas_24h": st["failures_24h"], "entidades": {
                k: {"ultimo_status": v["last_run"].status if v["last_run"] else None,
                    "idade_min": None if v["age_seconds"] is None else round(v["age_seconds"] / 60, 1)}
                for k, v in st["entities"].items()}}


@ferramenta("propor_sincronizacao", "PROPÕE rodar agora a sincronização (leitura) com o SisPrinter.", "gerente",
            {"type": "object", "properties": {"entidade": {"type": "string", "enum": ["all", "products", "inventory", "sales"]}}},
            escreve=True)
def propor_sincronizacao(ctx, entidade: str = "all"):
    return propor(ctx, "sincronizar", f"Sincronizar {'tudo' if entidade == 'all' else entidade} com o SisPrinter",
                  {"entidade": entidade})
