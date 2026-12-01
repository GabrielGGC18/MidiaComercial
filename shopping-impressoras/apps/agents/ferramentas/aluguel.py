from apps.catalog.models import RentalLead, RentalPlan

from . import ArgumentoInvalido, ferramenta
from ._util import agora, brl, propor


@ferramenta("planos_aluguel", "Planos de aluguel de impressoras ativos (preço, franquia, página extra).", "atendente")
def planos_aluguel(ctx):
    return {"as_of": agora(), "planos": [
        {"nome": p.name, "mensal": brl(p.monthly_price), "franquia": p.pages_included,
         "pagina_extra": f"R$ {p.extra_page_price:.3f}".replace(".", ","), "colorida": p.color, "equipamento": p.equipment}
        for p in RentalPlan.objects.filter(active=True)]}


@ferramenta("propostas_aluguel", "Interessados em aluguel (resumo por situação e os mais recentes, sem contato pessoal).",
            "gerente", {"type": "object", "properties": {"status": {"type": "string", "enum": RentalLead.Status.values}}})
def propostas_aluguel(ctx, status: str = ""):
    qs = RentalLead.objects.select_related("plan")
    if status:
        qs = qs.filter(status=status)
    return {"as_of": agora(), "total": qs.count(), "itens": [
        {"id": lead.id, "empresa": lead.company or "—", "plano": lead.plan.name if lead.plan else "Personalizado",
         "paginas_mes": lead.monthly_pages, "situacao": lead.get_status_display()} for lead in qs[:15]]}


@ferramenta("propor_status_aluguel", "PROPÕE mudar a situação de um interessado em aluguel. Uma pessoa confirma.",
            "gerente", {"type": "object", "properties": {"id": {"type": "integer"},
                                                       "status": {"type": "string", "enum": RentalLead.Status.values}},
                        "required": ["id", "status"]}, escreve=True)
def propor_status_aluguel(ctx, id: int, status: str):
    lead = RentalLead.objects.filter(pk=id).first()
    if lead is None:
        raise ArgumentoInvalido(f"Interessado {id} não encontrado.")
    return propor(ctx, "lead_aluguel", f"Marcar interessado #{id} como {RentalLead.Status(status).label}",
                  {"lead_id": id, "status": status})
