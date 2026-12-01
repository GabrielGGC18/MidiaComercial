from django.conf import settings

from ..adapters import get_adapter
from .sync_inventory import sync_inventory
from .sync_products import sync_products
from .sync_sales import sync_sales

ENTITIES = ("products", "inventory", "sales")


def run_sync(entity: str, adapter=None, trigger: str = "manual"):
    adapter = adapter or get_adapter()
    company = settings.SISPRINTER["COMPANY_ID"]
    fn = {"products": sync_products, "inventory": sync_inventory, "sales": sync_sales}[entity]
    return fn(adapter, company_id=company, trigger=trigger)


def run_full_sync(adapter=None, trigger: str = "manual"):
    """Ordem importa: produtos antes de estoque e vendas."""
    adapter = adapter or get_adapter()
    return [run_sync(e, adapter, trigger) for e in ENTITIES]
