from django.db.models import Q

from apps.catalog.models import Product
from apps.inventory.services import availability_map, low_stock_products

from . import ferramenta
from ._util import agora, brl


@ferramenta("buscar_estoque", "Disponibilidade online e preço de produtos (busca por nome, SKU ou marca).", "atendente",
            {"type": "object", "properties": {"busca": {"type": "string"}}, "required": ["busca"]})
def buscar_estoque(ctx, busca: str):
    qs = Product.objects.filter(active=True)
    for termo in busca.split()[:6]:
        qs = qs.filter(Q(name__icontains=termo) | Q(sku__icontains=termo) | Q(brand__icontains=termo))
    qs = list(qs[:10])
    amap = availability_map([p.id for p in qs])
    return {"as_of": agora(), "itens": [{
        "sku": p.sku, "nome": p.name, "preco": brl(p.price), "situacao": amap[p.id].label,
        "disponivel": None if amap[p.id].available is None else float(amap[p.id].available),
        "reservado": float(amap[p.id].reserved),
        "estoque_em": amap[p.id].as_of.isoformat(timespec="minutes") if amap[p.id].as_of else None,
    } for p in qs]}


@ferramenta("estoque_baixo", "Produtos com estoque baixo ou esgotados (para reposição).", "atendente",
            {"type": "object", "properties": {"limite": {"type": "number", "minimum": 0}}})
def estoque_baixo(ctx, limite=None):
    return {"as_of": agora(), "itens": [
        {"sku": p.sku, "nome": p.name, "disponivel": float(a.available), "situacao": a.label}
        for p, a in low_stock_products(limite)]}
