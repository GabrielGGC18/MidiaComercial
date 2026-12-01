from django.core.management.base import BaseCommand

from apps.integrations.sisprinter.adapters import get_adapter
from apps.integrations.sisprinter.services import ENTITIES, run_sync


class Command(BaseCommand):
    help = "Sincroniza dados do SisPrinter (leitura). Ex.: manage.py sync_sisprinter --entity inventory"

    def add_arguments(self, parser):
        parser.add_argument("--entity", choices=[*ENTITIES, "all"], default="all")
        parser.add_argument("--adapter", help="Sobrescreve SISPRINTER_ADAPTER")
        parser.add_argument("--discover", action="store_true", help="Lista tabelas do Firebird (homologação)")

    def handle(self, *args, entity, adapter, discover, **kw):
        ad = get_adapter(adapter)
        if discover:
            for t in ad.discover_tables():
                self.stdout.write(t)
            return
        for e in ENTITIES if entity == "all" else [entity]:
            run = run_sync(e, ad)
            self.stdout.write(f"{e}: {run.status} {run.counts}")
