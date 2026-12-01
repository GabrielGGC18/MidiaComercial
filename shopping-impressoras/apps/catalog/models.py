from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from apps.core.models import TimeStamped, money_field


class Category(TimeStamped):
    """Categoria comercial: pertence ao Django, nunca é sobrescrita pelo ERP."""

    name = models.CharField(max_length=120)
    slug = models.SlugField(unique=True)
    icon = models.CharField(max_length=40, blank=True, help_text="Nome do ícone (ex.: printer)")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "categoria"

    def __str__(self):
        return self.name


class Product(TimeStamped):
    # --- Campos sincronizados do ERP (fonte: SisPrinter) ---
    sku = models.CharField(max_length=60, db_index=True)
    name = models.CharField(max_length=255)
    barcode = models.CharField(max_length=60, blank=True, db_index=True)
    unit = models.CharField(max_length=10, default="UN")
    brand = models.CharField(max_length=80, blank=True)
    erp_price = money_field(default=0)
    cost = money_field(null=True, blank=True, help_text="Restrito ao admin")
    active = models.BooleanField(default=True)
    erp_synced_at = models.DateTimeField(null=True, blank=True)

    # --- Campos próprios da loja (fonte: Django) — a sincronização nunca altera ---
    slug = models.SlugField(max_length=280, unique=True, blank=True)
    category = models.ForeignKey(Category, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    web_price = money_field(null=True, blank=True, help_text="Preço promocional online; vazio = preço do ERP")
    short_description = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    image_url = models.URLField(blank=True)
    seo_title = models.CharField(max_length=160, blank=True)
    featured = models.BooleanField(default=False)
    published = models.BooleanField(default=True, help_text="Exibir na loja virtual")

    # Campos que o ERP é dono. Usado pelo mapper para garantir que nada além disso seja sobrescrito.
    ERP_OWNED_FIELDS = ("sku", "name", "barcode", "unit", "brand", "erp_price", "cost", "active")

    class Meta:
        ordering = ["name"]
        verbose_name = "produto"

    def __str__(self):
        return f"{self.sku} — {self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(f"{self.name}-{self.sku}")[:270] or "produto"
            slug, n = base, 2
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def price(self):
        """Preço de venda online: promoção do Django tem prioridade sobre o ERP."""
        return self.web_price if self.web_price is not None else self.erp_price

    @property
    def on_sale(self):
        return self.web_price is not None and self.web_price < self.erp_price

    def get_absolute_url(self):
        return reverse("store:product", args=[self.slug])


class RentalPlan(TimeStamped):
    """Plano de aluguel/locação de impressoras — conteúdo comercial gerido no Django.
    (Contratos de locação do ERP ficam fora do MVP; este módulo capta interessados.)"""

    name = models.CharField(max_length=120)
    slug = models.SlugField(unique=True)
    tagline = models.CharField(max_length=200, blank=True)
    equipment = models.CharField(max_length=200, help_text="Equipamento incluso")
    monthly_price = money_field()
    pages_included = models.PositiveIntegerField(help_text="Franquia mensal de páginas")
    extra_page_price = models.DecimalField(max_digits=8, decimal_places=3)
    color = models.BooleanField(default=False)
    features = models.TextField(blank=True, help_text="Um benefício por linha")
    image_url = models.URLField(blank=True)
    highlighted = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "monthly_price"]
        verbose_name = "plano de aluguel"
        verbose_name_plural = "planos de aluguel"

    def __str__(self):
        return self.name

    @property
    def feature_list(self):
        return [f.strip() for f in self.features.splitlines() if f.strip()]


class RentalLead(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Novo"
        CONTACTED = "contacted", "Em contato"
        WON = "won", "Fechado"
        LOST = "lost", "Perdido"

    plan = models.ForeignKey(RentalPlan, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="Plano de interesse")
    name = models.CharField("Nome", max_length=120)
    company = models.CharField("Empresa", max_length=120, blank=True)
    phone = models.CharField("WhatsApp / telefone", max_length=30)
    email = models.EmailField("E-mail", blank=True)
    monthly_pages = models.PositiveIntegerField("Páginas por mês (aprox.)", null=True, blank=True)
    message = models.TextField("Mensagem", blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "interessado em aluguel"
