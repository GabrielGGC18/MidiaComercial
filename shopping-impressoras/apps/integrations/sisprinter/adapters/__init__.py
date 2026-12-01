from django.conf import settings

from ..exceptions import AdapterNotConfigured


def get_adapter(name: str | None = None):
    name = (name or settings.SISPRINTER["ADAPTER"]).lower()
    if name == "mock":
        from .mock import MockAdapter

        return MockAdapter()
    if name == "api":
        from .api import SisPrinterAPIAdapter

        return SisPrinterAPIAdapter.from_settings()
    if name == "firebird":
        from .firebird import SisPrinterFirebirdAdapter

        return SisPrinterFirebirdAdapter.from_settings()
    if name == "csv":
        from .csv import SisPrinterCSVAdapter

        return SisPrinterCSVAdapter.from_settings()
    raise AdapterNotConfigured(f"Adapter desconhecido: {name}")
