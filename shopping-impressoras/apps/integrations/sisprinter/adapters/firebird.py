"""Conector somente leitura ao Firebird do SisPrinter.

ATENÇÃO: os nomes de tabelas/colunas do ERP são DESCONHECIDOS (seção 6.3). As consultas ficam em
`queries/*.sql` e só devem ser escritas após a descoberta do esquema em base de homologação.
Use usuário dedicado de leitura, transação read-only e nunca exponha a porta 3050 na internet.
"""
from pathlib import Path

from django.conf import settings

from ..exceptions import AdapterNotConfigured, AdapterUnavailable
from ..schemas import ExternalInventory, ExternalProduct, ExternalSale

QUERIES = Path(__file__).resolve().parent.parent / "queries"

DISCOVERY_SQL = """
SELECT TRIM(RDB$RELATION_NAME) AS TABLE_NAME
FROM RDB$RELATIONS
WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0 AND RDB$VIEW_BLR IS NULL
ORDER BY RDB$RELATION_NAME
"""


class SisPrinterFirebirdAdapter:
    name = "firebird"

    def __init__(self, dsn: str, user: str, password: str):
        if not (dsn and user and password):
            raise AdapterNotConfigured("Defina SISPRINTER_FIREBIRD_DSN/USER/PASSWORD")
        self.dsn, self.user, self.password = dsn, user, password

    @classmethod
    def from_settings(cls):
        c = settings.SISPRINTER
        return cls(c["FIREBIRD_DSN"], c["FIREBIRD_USER"], c["FIREBIRD_PASSWORD"])

    def _connect(self):
        try:
            from firebird.driver import TPB, Isolation, TraAccessMode, connect  # Firebird 3+
        except ImportError as exc:
            raise AdapterNotConfigured("Instale firebird-driver (ou fdb para Firebird 2.5)") from exc
        try:
            con = connect(self.dsn, user=self.user, password=self.password)
        except Exception as exc:  # noqa: BLE001
            raise AdapterUnavailable("Falha ao conectar ao Firebird") from exc
        tpb = TPB(access_mode=TraAccessMode.READ, isolation=Isolation.READ_COMMITTED_RECORD_VERSION)
        return con, con.transaction_manager(tpb.get_buffer())

    def _query(self, name: str, params=()):
        sql_file = QUERIES / f"{name}.sql"
        if not sql_file.exists():
            raise AdapterNotConfigured(f"Consulta {name}.sql ainda não homologada")
        con, tr = self._connect()
        try:
            tr.begin()
            cur = tr.cursor()
            cur.execute(sql_file.read_text(), params)
            cols = [d[0].lower() for d in cur.description]
            for row in cur:
                yield dict(zip(cols, row))
            tr.commit()
        finally:
            con.close()

    def discover_tables(self):
        con, tr = self._connect()
        try:
            tr.begin()
            cur = tr.cursor()
            cur.execute(DISCOVERY_SQL)
            return [r[0] for r in cur]
        finally:
            con.close()

    def get_products(self):
        for row in self._query("products"):
            yield ExternalProduct.model_validate(row)

    def get_inventory(self):
        for row in self._query("inventory"):
            yield ExternalInventory.model_validate(row)

    def get_sales(self, start, end):
        for row in self._query("sales", (start, end)):
            yield ExternalSale.model_validate(row)

    def health(self):
        try:
            con, _ = self._connect()
            con.close()
            return {"ok": True, "adapter": self.name}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "adapter": self.name, "detail": str(exc)}
