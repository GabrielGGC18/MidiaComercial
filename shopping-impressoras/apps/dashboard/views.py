import csv
import io
from datetime import timedelta
from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.catalog.models import Category, Product, RentalLead
from apps.integrations.health import integration_status
from apps.integrations.models import IntegrationRun
from apps.integrations.sisprinter.services import ENTITIES, run_sync
from apps.integrations.sisprinter.services.runner import AlreadyRunning
from apps.inventory.services import availability_map, low_stock_products
from apps.orders.models import Order
from apps.orders.services import CheckoutError, cancel_order, confirm_order
from apps.sales.models import Sale

from . import services


def staff_required(view):
    from django.contrib.admin.views.decorators import staff_member_required
    return staff_member_required(view, login_url="panel:login")


class LoginView(auth_views.LoginView):
    template_name = "panel/login.html"
    redirect_authenticated_user = True


def _days(request, default=30):
    try:
        return max(1, min(365, int(request.GET.get("dias", default))))
    except ValueError:
        return default


def _chart(daily, width=720, height=200):
    peak = max((d["total"] for d in daily), default=Decimal("0")) or Decimal("1")
    n = max(len(daily), 1)
    slot = width / n
    bars = []
    for i, d in enumerate(daily):
        h = float(d["total"] / peak) * (height - 24)
        bars.append({"x": round(i * slot + slot * 0.15, 1), "w": round(slot * 0.7, 1), "y": round(height - h, 1),
                     "h": round(h, 1), "day": d["day"], "total": d["total"], "count": d["count"]})
    return {"bars": bars, "width": width, "height": height, "peak": peak}


@staff_required
def dashboard(request):
    days = _days(request)
    start, end = services.period(days)
    ctx = {"days": days, "periods": [7, 30, 90]}
    if request.user.has_perm("sales.view_sale"):
        ctx["summary"] = services.compare(days)
        ctx["chart"] = _chart(services.daily_revenue(start, end))
        ctx["top"] = services.top_products(start, end, 6)
    ctx["orders"] = services.orders_overview()
    ctx["pending_orders"] = Order.objects.filter(status=Order.Status.PENDING)[:5]
    ctx["low_stock"] = low_stock_products()[:6]
    ctx["integration"] = integration_status(check_adapter=False)
    return render(request, "panel/dashboard.html", ctx)


@staff_required
@permission_required("orders.view_order", raise_exception=True)
def orders(request):
    qs = Order.objects.all()
    status = request.GET.get("status", "")
    if status:
        qs = qs.filter(status=status)
    if q := request.GET.get("q", "").strip():
        qs = qs.filter(Q(number__icontains=q) | Q(customer_name__icontains=q) | Q(erp_reference__icontains=q))
    page = Paginator(qs, 20).get_page(request.GET.get("pagina"))
    return render(request, "panel/orders.html", {"page": page, "status": status, "statuses": Order.Status.choices,
                                                 "q": request.GET.get("q", "")})


@staff_required
@permission_required("orders.view_order", raise_exception=True)
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.prefetch_related("items__product", "reservations"), pk=pk)
    amap = availability_map([i.product_id for i in order.items.all()])
    items = [{"item": i, "avail": amap[i.product_id]} for i in order.items.all()]
    return render(request, "panel/order_detail.html", {"order": order, "items": items})


@staff_required
@require_POST
@permission_required("orders.change_order", raise_exception=True)
def order_action(request, pk, action):
    order = get_object_or_404(Order, pk=pk)
    try:
        if action == "confirmar":
            confirm_order(order, request.POST.get("erp_reference", ""), request.user)
            messages.success(request, f"Pedido {order.number} confirmado.")
        elif action == "cancelar":
            cancel_order(order)
            messages.success(request, f"Pedido {order.number} cancelado e reserva liberada.")
        elif action == "enviado":
            Order.objects.filter(pk=pk, status__in=["confirmed", "reconciled"]).update(status=Order.Status.SHIPPED)
            messages.success(request, "Pedido marcado como enviado/retirado.")
    except CheckoutError as exc:
        messages.error(request, str(exc))
    return redirect("panel:order", pk=pk)


@staff_required
@permission_required("inventory.view_inventorysnapshot", raise_exception=True)
def inventory(request):
    qs = Product.objects.filter(active=True).select_related("category").exclude(unit="SV")
    if q := request.GET.get("q", "").strip():
        qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(brand__icontains=q))
    products = list(qs)
    amap = availability_map([p.id for p in products])
    rows = [{"p": p, "a": amap[p.id]} for p in products]
    state = request.GET.get("estado", "")
    if state:
        rows = [r for r in rows if r["a"].state == state]
    rows.sort(key=lambda r: (r["a"].available is None, r["a"].available or 0))
    counts = {s: sum(1 for r in [{"a": amap[p.id]} for p in products] if r["a"].state == s) for s in ("in", "low", "out", "stale", "unknown")}
    return render(request, "panel/inventory.html", {"rows": rows, "q": request.GET.get("q", ""), "state": state, "counts": counts,
                                                    "integration": integration_status(check_adapter=False)})


@staff_required
@permission_required("sales.view_sale", raise_exception=True)
def sales(request):
    days = _days(request)
    start, end = services.period(days)
    qs = Sale.objects.filter(sold_at__gte=start).prefetch_related("items")
    if st := request.GET.get("status"):
        qs = qs.filter(status=st)
    if ch := request.GET.get("canal"):
        qs = qs.filter(channel=ch)
    page = Paginator(qs, 25).get_page(request.GET.get("pagina"))
    return render(request, "panel/sales.html", {
        "page": page, "days": days, "summary": services.sales_summary(start, end),
        "statuses": Sale.Status.choices, "channels": Sale.Channel.choices,
        "status": request.GET.get("status", ""), "channel": request.GET.get("canal", ""), "periods": [7, 30, 90],
    })


class ProductWebForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["category", "web_price", "short_description", "description", "image_url", "seo_title", "featured", "published"]
        widgets = {"description": forms.Textarea(attrs={"rows": 5}), "short_description": forms.Textarea(attrs={"rows": 2})}


@staff_required
@permission_required("catalog.view_product", raise_exception=True)
def products(request):
    qs = Product.objects.select_related("category")
    if q := request.GET.get("q", "").strip():
        qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q))
    if c := request.GET.get("categoria"):
        qs = qs.filter(category__slug=c)
    page = Paginator(qs, 25).get_page(request.GET.get("pagina"))
    return render(request, "panel/products.html", {"page": page, "q": request.GET.get("q", ""),
                                                   "categories": Category.objects.all(), "cat": request.GET.get("categoria", "")})


@staff_required
@permission_required("catalog.view_product", raise_exception=True)
def product_edit(request, pk):
    p = get_object_or_404(Product, pk=pk)
    can_edit = request.user.has_perm("catalog.change_product")
    form = ProductWebForm(request.POST or None, instance=p)
    if request.method == "POST" and can_edit and form.is_valid():
        form.save()
        messages.success(request, "Dados da loja salvos. Campos do ERP não foram alterados.")
        return redirect("panel:product", pk=pk)
    return render(request, "panel/product_edit.html", {"p": p, "form": form, "can_edit": can_edit,
                                                       "avail": availability_map([p.id])[p.id],
                                                       "show_cost": request.user.has_perm("catalog.change_product")})


@staff_required
@permission_required("integrations.view_integrationrun", raise_exception=True)
def integration(request):
    return render(request, "panel/integration.html", {
        "st": integration_status(), "runs": IntegrationRun.objects.all()[:30], "entities": ENTITIES,
    })


@staff_required
@require_POST
@permission_required("integrations.add_integrationrun", raise_exception=True)
def integration_sync(request):
    entity = request.POST.get("entity", "all")
    for e in ENTITIES if entity == "all" else [entity]:
        try:
            run = run_sync(e, trigger="manual")
            messages.success(request, f"{e}: {run.get_status_display()} — {run.counts.get('read', 0)} lidos")
        except AlreadyRunning:
            messages.warning(request, f"{e}: já existe uma sincronização em andamento.")
        except Exception as exc:  # noqa: BLE001
            messages.error(request, f"{e}: falhou ({exc.__class__.__name__}). Veja o histórico.")
    return redirect("panel:integration")


@staff_required
def agent(request):
    from apps.agents.models import AgentConversation

    conv = AgentConversation.objects.filter(user=request.user).order_by("-created_at").first()
    if request.GET.get("nova"):
        conv = None
    return render(request, "panel/agent.html", {
        "conversation": conv, "history": conv.messages.all() if conv else [],
        "suggestions": ["Como foram as vendas nos últimos 7 dias?", "Quais produtos estão acabando?",
                        "Tem toner 58A?", "Quais os mais vendidos do mês?", "Há pedidos pendentes?",
                        "Status da integração com o SisPrinter"],
    })


@staff_required
@require_POST
def agent_ask(request):
    from apps.agents.service import ask

    text = request.POST.get("message", "").strip()[:1000]
    if not text:
        return JsonResponse({"error": "Mensagem vazia"}, status=400)
    msg = ask(request.user, text, request.POST.get("conversation") or None)
    return JsonResponse({"answer": msg.content, "conversation": msg.conversation_id,
                         "tools": [c["tool"] for c in msg.tool_calls]})


@staff_required
@permission_required("sales.view_sale", raise_exception=True)
def report_sales(request, fmt):
    days = _days(request)
    start = timezone.now() - timedelta(days=days)
    rows = [["Venda", "Data", "Status", "Canal", "Bruto", "Desconto", "Líquido", "Pedido online"]]
    for s in Sale.objects.filter(sold_at__gte=start).select_related("order"):
        rows.append([s.external_id, timezone.localtime(s.sold_at).strftime("%d/%m/%Y %H:%M"), s.get_status_display(),
                     s.get_channel_display(), s.gross_total, s.discount_total, s.net_total, s.order.number if s.order else ""])
    name = f"vendas-{days}d-{timezone.localdate():%Y%m%d}"
    if fmt == "xlsx":
        try:
            from openpyxl import Workbook
        except ImportError:
            fmt = "csv"
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = "Vendas"
            for r in rows:
                ws.append([float(c) if isinstance(c, Decimal) else c for c in r])
            buf = io.BytesIO()
            wb.save(buf)
            resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            resp["Content-Disposition"] = f'attachment; filename="{name}.xlsx"'
            return resp
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    resp.write("﻿")
    w = csv.writer(resp, delimiter=";")
    for r in rows:
        w.writerow([str(c).replace(".", ",") if isinstance(c, Decimal) else c for c in r])
    return resp


@staff_required
@permission_required("catalog.view_rentallead", raise_exception=True)
def rental_leads(request):
    if request.method == "POST" and request.user.has_perm("catalog.change_rentallead"):
        st = request.POST.get("status")
        if st in RentalLead.Status.values:
            RentalLead.objects.filter(pk=request.POST.get("lead")).update(status=st)
            messages.success(request, "Situação atualizada.")
        return redirect(request.get_full_path())
    qs = RentalLead.objects.select_related("plan")
    status = request.GET.get("status", "")
    if status:
        qs = qs.filter(status=status)
    page = Paginator(qs, 25).get_page(request.GET.get("pagina"))
    return render(request, "panel/rental_leads.html", {"page": page, "status": status, "statuses": RentalLead.Status.choices})
