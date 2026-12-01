from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand

from apps.catalog.models import Category
from apps.integrations.sisprinter.adapters.mock import MockAdapter
from apps.integrations.sisprinter.services import run_full_sync

CATEGORIES = [
    ("Impressoras", "impressoras", "printer"), ("Toners", "toners", "toner"), ("Tintas", "tintas", "drop"),
    ("Papéis e etiquetas", "papeis", "paper"), ("Acessórios", "acessorios", "plug"), ("Serviços", "servicos", "wrench"),
]

DESCRIPTIONS = {
    "IMP-L3250": ("Imprima até 4.500 páginas pretas com um kit de tintas. Wi-Fi Direct e app Epson Smart Panel.",
                  ""),
    "IMP-M236": ("Laser monocromática rápida (29 ppm), duplex automático e Wi-Fi. Ideal para escritórios.",
                 ""),
    "IMP-L4260": ("Tanque de tinta com duplex automático, tela LCD e baixo custo por página.", ""),
}


class Command(BaseCommand):
    help = "Cria categorias, usuários de demonstração e importa dados SIMULADOS do MockAdapter."

    def handle(self, *args, **kw):
        for i, (name, slug, icon) in enumerate(CATEGORIES):
            Category.objects.update_or_create(slug=slug, defaults={"name": name, "icon": icon, "order": i})
        runs = run_full_sync(MockAdapter(), trigger="seed")
        from apps.catalog.models import Product
        for sku, (desc, img) in DESCRIPTIONS.items():
            Product.objects.filter(sku=sku).update(short_description=desc, featured=True, image_url=img)
        Product.objects.filter(sku__in=["TON-CF258A", "TIN-544-CMY", "PAP-A4-500"]).update(featured=True)
        p = Product.objects.filter(sku="TON-CF258A").first()
        if p and p.web_price is None:
            p.web_price = p.erp_price - 10
            p.save(update_fields=["web_price"])

        from decimal import Decimal

        from apps.catalog.models import RentalPlan
        for i, (name, slug, tag, eq, price, pages, extra, color, hl, feats) in enumerate([
            ("Essencial", "essencial", "Para escritórios pequenos", "Multifuncional laser mono", "189.90", 1500, "0.060", False, False,
             "Toner incluso\nManutenção inclusa\nTroca do equipamento em caso de defeito"),
            ("Empresa", "empresa", "O mais escolhido", "Multifuncional laser mono duplex + rede", "349.90", 4000, "0.045", False, True,
             "Toner incluso\nAtendimento técnico em até 24h\nDigitalização em rede\nRelatório mensal de uso"),
            ("Cor Pro", "cor-pro", "Para quem imprime em cores", "Multifuncional laser colorida", "599.90", 3000, "0.180", True, False,
             "Suprimentos coloridos inclusos\nAtendimento prioritário\nInstalação e treinamento"),
        ]):
            RentalPlan.objects.update_or_create(slug=slug, defaults=dict(
                name=name, tagline=tag, equipment=eq, monthly_price=Decimal(price), pages_included=pages,
                extra_page_price=Decimal(extra), color=color, highlighted=hl, features=feats, order=i))

        staff, _ = Group.objects.get_or_create(name="Atendimento")
        staff.permissions.set(Permission.objects.filter(codename__in=[
            "view_order", "change_order", "view_rentallead", "change_rentallead", "view_inventorysnapshot", "view_product", "view_integrationrun",
        ]))
        mgr, _ = Group.objects.get_or_create(name="Gerência")
        mgr.permissions.set(Permission.objects.filter(content_type__app_label__in=[
            "catalog", "inventory", "sales", "orders", "integrations", "agents"]))
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", "", "admin123")
        if not User.objects.filter(username="atendente").exists():
            u = User.objects.create_user("atendente", password="atendente123", is_staff=True, first_name="Atendente")
            u.groups.add(staff)
        for r in runs:
            self.stdout.write(f"{r.entity}: {r.status} {r.counts}")
        self.stdout.write(self.style.SUCCESS("Demo pronta. Usuários: admin/admin123 e atendente/atendente123 (DEV apenas)."))
