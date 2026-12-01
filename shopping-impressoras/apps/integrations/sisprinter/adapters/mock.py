"""Dados fictícios e determinísticos para desenvolver loja, painel e agente sem o ERP.

Todos os produtos são marcados como fictícios no catálogo de exemplo; nunca use em produção.
"""
import random
from datetime import datetime, timedelta
from decimal import Decimal

from django.utils import timezone

from ..exceptions import AdapterUnavailable
from ..schemas import ExternalInventory, ExternalProduct, ExternalSale, ExternalSaleItem

# (sku, nome, marca, grupo, preço, custo, unidade)
CATALOG = [
    ("IMP-L3250", "Impressora Multifuncional Tanque de Tinta L3250 Wi-Fi", "Epson", "impressoras", "1299.00", "980.00", "UN"),
    ("IMP-L4260", "Impressora Multifuncional Tanque de Tinta L4260 Duplex", "Epson", "impressoras", "1649.00", "1240.00", "UN"),
    ("IMP-M236", "Impressora Multifuncional Laser Mono M236sdw", "HP", "impressoras", "1899.00", "1450.00", "UN"),
    ("IMP-DCP1617", "Impressora Multifuncional Laser DCP-1617NW", "Brother", "impressoras", "1399.00", "1050.00", "UN"),
    ("IMP-G3110", "Impressora Multifuncional MegaTank G3110", "Canon", "impressoras", "1149.00", "870.00", "UN"),
    ("IMP-C3010", "Impressora Laser Colorida C3010 Wi-Fi", "Pantum", "impressoras", "2299.00", "1720.00", "UN"),
    ("IMP-ZD220", "Impressora Térmica de Etiquetas ZD220", "Zebra", "impressoras", "1590.00", "1180.00", "UN"),
    ("TON-CF258A", "Toner Compatível CF258A (58A) 3k páginas", "Shopping", "toners", "89.90", "38.00", "UN"),
    ("TON-TN1060", "Toner Compatível TN-1060 1k páginas", "Shopping", "toners", "49.90", "19.00", "UN"),
    ("TON-W1105A", "Toner Original W1105A (105A)", "HP", "toners", "329.00", "245.00", "UN"),
    ("TON-D111S", "Toner Compatível MLT-D111S", "Shopping", "toners", "59.90", "22.00", "UN"),
    ("TIN-544-BK", "Garrafa de Tinta T544 Preta 65ml", "Epson", "tintas", "54.90", "36.00", "UN"),
    ("TIN-544-CMY", "Kit Garrafas de Tinta T544 Coloridas (C/M/Y)", "Epson", "tintas", "149.90", "102.00", "KIT"),
    ("TIN-GI190", "Garrafa de Tinta GI-190 Preta 135ml", "Canon", "tintas", "64.90", "41.00", "UN"),
    ("TIN-SUB-1L", "Tinta Sublimática 1 Litro (por litro)", "Shopping", "tintas", "119.00", "58.00", "L"),
    ("PAP-A4-500", "Papel Sulfite A4 75g — Resma 500 folhas", "Chamex", "papeis", "32.90", "23.50", "RS"),
    ("PAP-FOTO-A4", "Papel Fotográfico Glossy A4 180g — 50 folhas", "Shopping", "papeis", "39.90", "18.00", "PC"),
    ("PAP-ETQ-100", "Rolo de Etiquetas Térmicas 100x150 — 500un", "Shopping", "papeis", "44.90", "21.00", "RL"),
    ("PEC-CAB-USB", "Cabo USB para Impressora 1,8m", "Shopping", "acessorios", "19.90", "6.00", "UN"),
    ("PEC-ALMOF", "Kit Almofadas de Limpeza (Reset) Epson", "Shopping", "acessorios", "79.90", "31.00", "KIT"),
    ("SRV-MANUT", "Serviço de Limpeza e Manutenção Preventiva", "Shopping", "servicos", "150.00", "40.00", "SV"),
    ("SRV-RESET", "Serviço de Reset de Almofadas", "Shopping", "servicos", "90.00", "15.00", "SV"),
]

LOCATIONS = [("1", "Loja Centro"), ("2", "Depósito")]


class MockAdapter:
    name = "mock"

    def __init__(self, seed: int = 42, fail: bool = False, now: datetime | None = None):
        self.seed = seed
        self.fail = fail
        self.now = now or timezone.now()

    def _check(self):
        if self.fail:
            raise AdapterUnavailable("ERP simulado indisponível")

    def get_products(self):
        self._check()
        for i, (sku, name, brand, grp, price, cost, unit) in enumerate(CATALOG, start=1):
            yield ExternalProduct(
                external_id=str(1000 + i), sku=sku, name=name, brand=brand, unit=unit,
                barcode=f"789{(10**9 + i * 7919) % 10**10:010d}",
                price=Decimal(price), cost=Decimal(cost), category_hint=grp,
                active=True, updated_at=self.now,
            )

    def get_inventory(self):
        self._check()
        # Variação por intervalo de 5 min: estoque "mexe" entre sincronizações, mas é reprodutível.
        rnd = random.Random(self.seed + int(self.now.timestamp() // 300))
        for i, (sku, *_rest) in enumerate(CATALOG, start=1):
            if sku.startswith("SRV"):
                continue  # serviço não tem estoque
            base = 0 if sku == "IMP-C3010" else rnd.randint(0, 4 if sku.startswith("IMP") else 40)
            if sku == "IMP-L4260":
                base = 1  # cenário "última unidade" (depósito fica com 1 // 2 = 0)
            for loc_id, loc_name in LOCATIONS:
                yield ExternalInventory(
                    product_external_id=str(1000 + i), location_external_id=loc_id,
                    location_name=loc_name, quantity=Decimal(base if loc_id == "1" else base // 2), as_of=self.now,
                )

    def get_sales(self, start, end):
        self._check()
        rnd = random.Random(self.seed)
        day = (self.now - timedelta(days=90)).replace(hour=9, minute=0, second=0, microsecond=0)
        seq = 0
        while day <= self.now:
            weekday_factor = 0.4 if day.weekday() == 6 else 1.0
            for _ in range(int(rnd.randint(3, 11) * weekday_factor)):
                seq += 1
                sold_at = day + timedelta(minutes=rnd.randint(0, 9 * 60))
                n_items = rnd.choice([1, 1, 1, 2, 2, 3])
                picks = rnd.sample(range(len(CATALOG)), n_items)
                items, gross = [], Decimal("0")
                for k, idx in enumerate(picks):
                    sku, name = CATALOG[idx][0], CATALOG[idx][1]
                    qty = Decimal(rnd.choice([1, 1, 1, 2, 3]) if not sku.startswith("IMP") else 1)
                    unit_price = Decimal(CATALOG[idx][4])
                    items.append(ExternalSaleItem(
                        external_item_id=f"{seq}-{k}", product_external_id=str(1001 + idx),
                        description=name, quantity=qty, unit_price=unit_price,
                    ))
                    gross += qty * unit_price
                discount = (gross * Decimal(rnd.choice([0, 0, 0, 5]))/100).quantize(Decimal("0.01"))
                status = "canceled" if rnd.random() < 0.03 else "completed"
                if start <= sold_at < end and sold_at <= self.now:
                    yield ExternalSale(
                        external_id=f"V{seq:06d}", sold_at=sold_at, status=status,
                        channel=rnd.choice(["store"] * 8 + ["phone"] * 2),
                        gross_total=gross, discount_total=discount, net_total=gross - discount,
                        customer_name="Consumidor final", items=items,
                    )
            day += timedelta(days=1)

    def health(self):
        return {"ok": not self.fail, "adapter": self.name, "detail": "Dados simulados (não é o ERP real)"}
