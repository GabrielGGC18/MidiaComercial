"""Disponibilidade online = estoque do ERP (locais que vendem online) − reservas ativas − margem.

Diferencia três estados: disponível, esgotado (zero conhecido) e desconhecido/desatualizado.
"""
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Max, Q, Sum
from django.utils import timezone

from .models import InventorySnapshot, StockReservation


@dataclass(frozen=True)
class Availability:
    product_id: int
    physical: Decimal | None
    reserved: Decimal
    available: Decimal | None
    as_of: object  # datetime | None
    stale: bool

    @property
    def state(self) -> str:
        if self.physical is None:
            return "unknown"
        if self.stale:
            return "stale"
        if self.available <= 0:
            return "out"
        if self.available <= settings.STORE["LOW_STOCK_THRESHOLD"]:
            return "low"
        return "in"

    @property
    def can_sell(self) -> bool:
        return self.state in ("in", "low")

    @property
    def label(self) -> str:
        st = self.state
        if st == "low":
            n = int(self.available)
            return "Última unidade" if n == 1 else f"Últimas {n} unidades"
        return {"in": "Em estoque", "out": "Esgotado"}.get(st, "Consultar disponibilidade")


def _max_age():
    return timedelta(seconds=settings.SISPRINTER["STOCK_MAX_AGE_SECONDS"])


def availability_map(product_ids=None) -> dict[int, Availability]:
    snaps = InventorySnapshot.objects.filter(location__sells_online=True)
    res = StockReservation.objects.filter(status=StockReservation.Status.ACTIVE, expires_at__gt=timezone.now())
    if product_ids is not None:
        snaps, res = snaps.filter(product_id__in=product_ids), res.filter(product_id__in=product_ids)
    physical = {r["product_id"]: r for r in snaps.values("product_id").annotate(q=Sum("quantity"), at=Max("source_as_of"))}
    reserved = dict(res.values("product_id").annotate(q=Sum("quantity")).values_list("product_id", "q"))
    margin = Decimal(settings.STORE["SAFETY_MARGIN"])
    now, max_age = timezone.now(), _max_age()
    ids = set(product_ids) if product_ids is not None else set(physical) | set(reserved)
    out = {}
    for pid in ids:
        row = physical.get(pid)
        r = reserved.get(pid) or Decimal("0")
        if row is None:
            out[pid] = Availability(pid, None, r, None, None, True)
            continue
        avail = max(Decimal("0"), row["q"] - r - margin)
        out[pid] = Availability(pid, row["q"], r, avail, row["at"], now - row["at"] > max_age)
    return out


def availability(product_id: int) -> Availability:
    return availability_map([product_id])[product_id]


def low_stock_products(threshold=None):
    from apps.catalog.models import Product

    threshold = Decimal(threshold if threshold is not None else settings.STORE["LOW_STOCK_THRESHOLD"])
    products = Product.objects.filter(active=True).exclude(unit="SV").exclude(sku__startswith="SRV")
    amap = availability_map(list(products.values_list("id", flat=True)))
    rows = []
    for p in products:
        a = amap[p.id]
        if a.available is not None and a.available <= threshold:
            rows.append((p, a))
    return sorted(rows, key=lambda x: (x[1].available, x[0].name))


def stock_age_seconds():
    last = InventorySnapshot.objects.aggregate(m=Max("source_as_of"))["m"]
    return None if last is None else (timezone.now() - last).total_seconds()


def stock_q_sellable():
    return Q(snapshots__location__sells_online=True)
