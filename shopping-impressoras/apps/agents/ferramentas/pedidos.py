from django.utils import timezone

from apps.orders.models import Order

from . import ArgumentoInvalido, ferramenta
from ._util import agora, brl, propor


def _pedido(numero: str) -> Order:
    o = Order.objects.filter(number=numero.strip().upper()).first()
    if o is None:
        raise ArgumentoInvalido(f"Pedido {numero} não encontrado.")
    return o


@ferramenta("situacao_pedidos", "Situação de um pedido online (pelo número) ou lista dos pendentes.", "atendente",
            {"type": "object", "properties": {"numero": {"type": "string"}}})
def situacao_pedidos(ctx, numero: str = ""):
    qs = Order.objects.filter(number=numero.upper()) if numero else Order.objects.filter(status=Order.Status.PENDING)
    return {"as_of": agora(), "pedidos": [
        {"numero": o.number, "status": o.get_status_display(), "total": brl(o.total), "recebimento": o.get_fulfillment_display(),
         "criado": timezone.localtime(o.created_at).isoformat(timespec="minutes"), "ref_erp": o.erp_reference or None}
        for o in qs[:20]]}


@ferramenta("propor_confirmar_pedido", "PROPÕE confirmar um pedido pendente informando o nº da venda no SisPrinter. "
            "Não executa: uma pessoa confirma no painel.", "atendente",
            {"type": "object", "properties": {"numero": {"type": "string"}, "ref_erp": {"type": "string"}},
             "required": ["numero", "ref_erp"]}, escreve=True)
def propor_confirmar_pedido(ctx, numero: str, ref_erp: str):
    o = _pedido(numero)
    if o.status != Order.Status.PENDING:
        raise ArgumentoInvalido(f"Pedido {o.number} não está pendente ({o.get_status_display()}).")
    return propor(ctx, "conf_pedido", f"Confirmar {o.number} com a venda {ref_erp} do SisPrinter",
                  {"pedido_id": o.id, "numero": o.number, "ref_erp": ref_erp.strip()},
                  motivos=[f"Total {brl(o.total)}", "Confira o estoque físico antes de confirmar"])


@ferramenta("propor_cancelar_pedido", "PROPÕE cancelar um pedido online e liberar a reserva. Uma pessoa confirma.",
            "atendente", {"type": "object", "properties": {"numero": {"type": "string"}, "motivo": {"type": "string"}},
                          "required": ["numero"]}, escreve=True)
def propor_cancelar_pedido(ctx, numero: str, motivo: str = ""):
    o = _pedido(numero)
    if o.status in (Order.Status.RECONCILED, Order.Status.SHIPPED, Order.Status.CANCELED):
        raise ArgumentoInvalido(f"Pedido {o.number} não pode ser cancelado pelo site ({o.get_status_display()}).")
    return propor(ctx, "canc_pedido", f"Cancelar {o.number}", {"pedido_id": o.id, "numero": o.number, "motivo": motivo},
                  motivos=[motivo] if motivo else [])
