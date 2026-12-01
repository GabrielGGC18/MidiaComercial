"""Carrinho em sessão: guarda só ids e quantidades; preço é sempre recalculado no servidor."""
from decimal import Decimal

from apps.catalog.models import Product

KEY = "cart"
MAX_QTY = 99


class Cart:
    def __init__(self, request):
        self.session = request.session
        self.data: dict[str, int] = self.session.get(KEY, {})

    def _save(self):
        self.session[KEY] = self.data
        self.session.modified = True

    def add(self, product_id: int, qty: int = 1):
        self.data[str(product_id)] = min(MAX_QTY, self.data.get(str(product_id), 0) + max(1, qty))
        self._save()

    def set(self, product_id: int, qty: int):
        if qty <= 0:
            self.data.pop(str(product_id), None)
        else:
            self.data[str(product_id)] = min(MAX_QTY, qty)
        self._save()

    def clear(self):
        self.data = {}
        self._save()

    @property
    def count(self) -> int:
        return sum(self.data.values())

    def lines(self):
        products = Product.objects.filter(id__in=[int(k) for k in self.data], active=True, published=True)
        out = []
        for p in products:
            q = self.data[str(p.id)]
            out.append({"product": p, "quantity": q, "total": p.price * q})
        return out

    def total(self, lines=None) -> Decimal:
        return sum((line["total"] for line in (lines or self.lines())), Decimal("0"))
