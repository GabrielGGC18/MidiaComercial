from django.core.management.base import BaseCommand

from apps.agents.avaliacao import avaliar_offline, avaliar_provedor, relatorio


class Command(BaseCommand):
    help = "Mede a acurácia do agente nas frases de tests/frases_loja.json (não grava nada)."

    def add_arguments(self, parser):
        parser.add_argument("--provedor", default="offline", choices=["offline", "claude"])

    def handle(self, *a, provedor, **kw):
        if provedor == "offline":
            fn = avaliar_offline
        else:
            from apps.agents.provedores.claude import ProvedorClaude
            p = ProvedorClaude()
            fn = lambda t: avaliar_provedor(t, p)  # noqa: E731
        r = relatorio(fn)
        self.stdout.write(f"Frases 100% corretas: {r['frases_ok']}/{r['frases']}")
        for campo, (ok, tot) in sorted(r["campos"].items()):
            self.stdout.write(f"  {campo:12} {ok}/{tot}")
        for texto, campo, esp, obt in r["erros"]:
            self.stdout.write(self.style.WARNING(f"  ✗ {texto!r}: {campo} esperado={esp!r} obtido={obt!r}"))
