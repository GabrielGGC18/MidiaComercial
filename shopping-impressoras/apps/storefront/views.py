from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.catalog.models import Category, Product, RentalPlan
from apps.inventory.services import availability_map
from apps.orders.models import Order
from apps.orders.services import CartLine, CheckoutError, place_order

from .cart import Cart
from .forms import CheckoutForm, RentalLeadForm

SORTS = {"relevancia": ("-featured", "name"), "menor-preco": ("erp_price",), "maior-preco": ("-erp_price",), "nome": ("name",)}
SORT_LABELS = {"relevancia": "Relevância", "menor-preco": "Menor preço", "maior-preco": "Maior preço", "nome": "Nome (A–Z)"}


def _with_availability(products):
    products = list(products)
    amap = availability_map([p.id for p in products])
    for p in products:
        p.avail = amap[p.id]
    return products


def home(request):
    base = Product.objects.filter(active=True, published=True).select_related("category")
    featured = _with_availability(base.filter(featured=True)[:8])
    deals = _with_availability([p for p in base.filter(web_price__isnull=False) if p.on_sale][:4])
    plans = RentalPlan.objects.filter(active=True)
    return render(request, "store/home.html", {
        "featured": featured, "deals": deals, "plans": plans[:3],
        "rental_from": plans.order_by("monthly_price").first(),
        "product_count": base.count(), "showcase": base.exclude(image_url="")[:3] or base[:3],
    })


def rental(request, slug=None):
    plans = RentalPlan.objects.filter(active=True)
    selected = plans.filter(slug=slug).first() if slug else None
    form = RentalLeadForm(request.POST or None, initial={"plan": selected})
    form.fields["plan"].queryset = plans
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Recebemos seu pedido de proposta! Nossa equipe entra em contato em até 1 dia útil.")
        return redirect("store:rental")
    return render(request, "store/rental.html", {"plans": plans, "form": form, "selected": selected})


def catalog(request, category=None):
    qs = Product.objects.filter(active=True, published=True).select_related("category")
    current = None
    if category:
        current = get_object_or_404(Category, slug=category)
        qs = qs.filter(category=current)
    q = request.GET.get("q", "").strip()
    if q:
        for term in q.split():
            qs = qs.filter(Q(name__icontains=term) | Q(sku__icontains=term) | Q(brand__icontains=term))
    brands = sorted(set(qs.exclude(brand="").values_list("brand", flat=True)))
    if b := request.GET.get("marca"):
        qs = qs.filter(brand=b)
    sort = request.GET.get("ordem", "relevancia")
    qs = qs.order_by(*SORTS.get(sort, SORTS["relevancia"]))
    page = Paginator(qs, 12).get_page(request.GET.get("pagina"))
    page.object_list = _with_availability(page.object_list)
    if request.GET.get("disponivel"):
        page.object_list = [p for p in page.object_list if p.avail.can_sell]
    return render(request, "store/catalog.html", {
        "page": page, "current": current, "q": q, "brands": brands, "sort": sort, "sorts": SORT_LABELS,
        "brand": request.GET.get("marca", ""),
    })


def product_detail(request, slug):
    p = get_object_or_404(Product.objects.select_related("category"), slug=slug, active=True, published=True)
    p.avail = availability_map([p.id])[p.id]
    related = _with_availability(
        Product.objects.filter(category=p.category, active=True, published=True).exclude(pk=p.pk)[:4]
    ) if p.category else []
    return render(request, "store/product.html", {"p": p, "related": related})


@require_POST
def cart_add(request, product_id):
    p = get_object_or_404(Product, pk=product_id, active=True, published=True)
    try:
        qty = int(request.POST.get("quantity", 1))
    except ValueError:
        qty = 1
    Cart(request).add(p.id, qty)
    messages.success(request, f"{p.name} adicionado ao carrinho.")
    return redirect(request.POST.get("next") or "store:cart")


@require_POST
def cart_update(request, product_id):
    try:
        qty = int(request.POST.get("quantity", 0))
    except ValueError:
        qty = 0
    Cart(request).set(product_id, qty)
    return redirect("store:cart")


def cart(request):
    c = Cart(request)
    lines = c.lines()
    amap = availability_map([line["product"].id for line in lines])
    for line in lines:
        line["avail"] = amap[line["product"].id]
    return render(request, "store/cart.html", {"lines": lines, "total": c.total(lines)})


def checkout(request):
    c = Cart(request)
    lines = c.lines()
    if not lines:
        return redirect("store:cart")
    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = {k: v for k, v in form.cleaned_data.items() if k != "accept"}
        try:
            order = place_order([CartLine(line["product"].id, Decimal(line["quantity"])) for line in lines], data)
        except CheckoutError as exc:
            messages.error(request, str(exc))
            return redirect("store:cart")
        c.clear()
        return redirect(order.get_absolute_url())
    return render(request, "store/checkout.html", {"form": form, "lines": lines, "total": c.total(lines)})


def order_status(request, token):
    order = get_object_or_404(Order.objects.prefetch_related("items"), public_token=token)
    steps = [("pending", "Recebido"), ("confirmed", "Confirmado"), ("reconciled", "Separado"), ("shipped", "Entregue")]
    order_idx = next((i for i, (k, _) in enumerate(steps) if k == order.status), -1)
    return render(request, "store/order.html", {"order": order, "steps": steps, "order_idx": order_idx})
