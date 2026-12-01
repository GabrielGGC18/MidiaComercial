"""Importação de arquivos exportados do ERP (layout a homologar).

Arquivos esperados em SISPRINTER_CSV_DIR: produtos.csv, estoque.csv (UTF-8, separador ';').
"""
import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from ..exceptions import AdapterNotConfigured
from ..schemas import ExternalInventory, ExternalProduct


def _dec(v: str) -> Decimal:
    return Decimal((v or "0").replace(".", "").replace(",", ".")) if "," in (v or "") else Decimal(v or "0")


class SisPrinterCSVAdapter:
    name = "csv"

    def __init__(self, directory: str):
        self.dir = Path(directory)
        if not self.dir.is_dir():
            raise AdapterNotConfigured(f"Diretório de exportação não encontrado: {directory}")

    @classmethod
    def from_settings(cls):
        return cls(settings.SISPRINTER["CSV_DIR"])

    def _rows(self, filename):
        path = self.dir / filename
        if not path.exists():
            return
        with path.open(encoding="utf-8-sig", newline="") as fh:
            yield from csv.DictReader(fh, delimiter=";")

    def _mtime(self, filename):
        p = self.dir / filename
        return datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.get_current_timezone())

    def get_products(self):
        for r in self._rows("produtos.csv"):
            yield ExternalProduct(
                external_id=r["codigo"], sku=r.get("sku") or r["codigo"], name=r["descricao"],
                barcode=r.get("ean", ""), unit=r.get("unidade", "UN"), brand=r.get("marca", ""),
                price=_dec(r["preco"]), active=r.get("ativo", "S").upper() == "S",
                category_hint=r.get("grupo", ""),
            )

    def get_inventory(self):
        as_of = self._mtime("estoque.csv") if (self.dir / "estoque.csv").exists() else timezone.now()
        for r in self._rows("estoque.csv"):
            yield ExternalInventory(
                product_external_id=r["codigo"], location_external_id=r.get("deposito", "1"),
                location_name=r.get("deposito_nome", "Loja"), quantity=_dec(r["quantidade"]), as_of=as_of,
            )

    def get_sales(self, start, end):
        return iter(())  # layout de vendas ainda não definido

    def health(self):
        return {"ok": self.dir.is_dir(), "adapter": self.name, "detail": str(self.dir)}
