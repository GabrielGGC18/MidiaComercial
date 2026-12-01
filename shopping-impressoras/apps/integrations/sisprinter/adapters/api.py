"""Adapter HTTP para uma API oficial do SisPrinter — ainda NÃO CONFIRMADA pelo fornecedor.

Os caminhos abaixo são placeholders e devem ser substituídos pela documentação oficial.
"""
from django.conf import settings

from ..exceptions import AdapterNotConfigured, AdapterUnavailable
from ..schemas import ExternalInventory, ExternalProduct, ExternalSale


class SisPrinterAPIAdapter:
    name = "api"
    ENDPOINTS = {"products": "/produtos", "inventory": "/estoque", "sales": "/vendas"}  # A CONFIRMAR

    def __init__(self, base_url: str, token: str, timeout: float = 20.0):
        if not base_url or not token:
            raise AdapterNotConfigured("Defina SISPRINTER_API_BASE_URL e SISPRINTER_API_TOKEN")
        import httpx

        self.client = httpx.Client(
            base_url=base_url, timeout=timeout,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            transport=httpx.HTTPTransport(retries=2),
        )

    @classmethod
    def from_settings(cls):
        cfg = settings.SISPRINTER
        return cls(cfg["API_BASE_URL"], cfg["API_TOKEN"])

    def _paginate(self, path, params=None):
        import httpx

        params = dict(params or {}, page=1)
        while True:
            try:
                resp = self.client.get(path, params=params)
                resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise AdapterUnavailable(f"API SisPrinter: {exc.__class__.__name__}") from exc
            data = resp.json()
            yield from data.get("items", [])
            if not data.get("next"):
                break
            params["page"] += 1

    def get_products(self):
        for row in self._paginate(self.ENDPOINTS["products"]):
            yield ExternalProduct.model_validate(row)

    def get_inventory(self):
        for row in self._paginate(self.ENDPOINTS["inventory"]):
            yield ExternalInventory.model_validate(row)

    def get_sales(self, start, end):
        for row in self._paginate(self.ENDPOINTS["sales"], {"inicio": start.isoformat(), "fim": end.isoformat()}):
            yield ExternalSale.model_validate(row)

    def health(self):
        try:
            self.client.get("/", timeout=5).raise_for_status()
            return {"ok": True, "adapter": self.name}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "adapter": self.name, "detail": exc.__class__.__name__}
