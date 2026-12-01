"""Normalização: schema externo -> campos do modelo Django. Sem acesso a banco."""
from .schemas import ExternalProduct


def product_fields(ext: ExternalProduct) -> dict:
    """Somente campos que o ERP é dono (Product.ERP_OWNED_FIELDS). Fotos, SEO e promoções nunca entram aqui."""
    fields = {
        "sku": ext.sku,
        "name": ext.name,
        "barcode": ext.barcode,
        "unit": ext.unit.upper()[:10],
        "brand": ext.brand,
        "erp_price": ext.price,
        "active": ext.active,
    }
    if ext.cost is not None:
        fields["cost"] = ext.cost
    return fields
