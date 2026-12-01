"""Contrato único de leitura do ERP (seção 5.1). Escrita terá contrato separado após homologação."""
from datetime import datetime
from typing import Iterable, Protocol, runtime_checkable

from .schemas import ExternalInventory, ExternalProduct, ExternalSale


@runtime_checkable
class ERPAdapter(Protocol):
    name: str

    def get_products(self) -> Iterable[ExternalProduct]: ...

    def get_inventory(self) -> Iterable[ExternalInventory]: ...

    def get_sales(self, start: datetime, end: datetime) -> Iterable[ExternalSale]: ...

    def health(self) -> dict: ...


class ERPWriter(Protocol):
    """Futuro (8.2): só habilitado com SISPRINTER_WRITE_ENABLED=true e interface homologada."""

    def register_order(self, order_number: str, idempotency_key: str, items: list[dict]) -> str: ...
