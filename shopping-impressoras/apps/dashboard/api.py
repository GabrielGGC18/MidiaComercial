from django.db.models import Q
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny, DjangoModelPermissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from apps.integrations.api.auth import IsStaffNotConnector
from apps.inventory.services import availability_map
from apps.orders.models import Order
from apps.orders.services import CheckoutError, confirm_order
from apps.sales.models import Sale

from . import services


class PublicProductSerializer(serializers.ModelSerializer):
    price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    category = serializers.CharField(source="category.slug", default=None)
    availability = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "sku", "slug", "name", "brand", "unit", "price", "erp_price", "on_sale",
                  "short_description", "image_url", "category", "availability"]

    def get_availability(self, obj):
        a = self.context["amap"].get(obj.id)
        return {"state": a.state, "label": a.label} if a else None


class PublicProductsView(generics.ListAPIView):
    """Catálogo público: sem custo, sem quantidade exata."""

    permission_classes = [AllowAny]
    serializer_class = PublicProductSerializer

    def get_queryset(self):
        qs = Product.objects.filter(active=True, published=True).select_related("category")
        if q := self.request.query_params.get("q"):
            qs = qs.filter(Q(name__icontains=q) | Q(sku__icontains=q) | Q(brand__icontains=q))
        if c := self.request.query_params.get("category"):
            qs = qs.filter(category__slug=c)
        return qs

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["amap"] = availability_map(list(self.get_queryset().values_list("id", flat=True)))
        return ctx


class StaffPerm(DjangoModelPermissions):
    perms_map = {**DjangoModelPermissions.perms_map, "GET": ["%(app_label)s.view_%(model_name)s"]}


class InventoryView(APIView):
    permission_classes = [IsStaffNotConnector]

    def get(self, request):
        if not request.user.has_perm("inventory.view_inventorysnapshot"):
            return Response(status=403)
        products = list(Product.objects.filter(active=True))
        amap = availability_map([p.id for p in products])
        return Response([{
            "sku": p.sku, "name": p.name, "physical": amap[p.id].physical, "reserved": amap[p.id].reserved,
            "available": amap[p.id].available, "state": amap[p.id].state, "as_of": amap[p.id].as_of,
        } for p in products])


class SaleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sale
        fields = ["external_id", "sold_at", "status", "channel", "gross_total", "discount_total", "net_total", "order"]


class SalesView(generics.ListAPIView):
    permission_classes = [IsStaffNotConnector, StaffPerm]
    serializer_class = SaleSerializer
    queryset = Sale.objects.all()

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if p.get("start"):
            qs = qs.filter(sold_at__date__gte=p["start"])
        if p.get("end"):
            qs = qs.filter(sold_at__date__lte=p["end"])
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        return qs


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ["id", "number", "status", "payment_status", "total", "erp_reference", "created_at", "fulfillment"]


class OrdersView(generics.ListAPIView):
    permission_classes = [IsStaffNotConnector, StaffPerm]
    serializer_class = OrderSerializer
    queryset = Order.objects.all()


class ReconcileOrderView(APIView):
    permission_classes = [IsStaffNotConnector]

    def post(self, request, pk):
        if not request.user.has_perm("orders.change_order"):
            return Response(status=403)
        order = generics.get_object_or_404(Order, pk=pk)
        try:
            order = confirm_order(order, request.data.get("erp_reference", ""), request.user)
        except CheckoutError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(OrderSerializer(order).data)


class DashboardView(APIView):
    permission_classes = [IsStaffNotConnector]

    def get(self, request):
        if not request.user.has_perm("sales.view_sale"):
            return Response(status=403)
        days = int(request.query_params.get("days", 30))
        s = services.compare(days)
        start, end = services.period(days)
        return Response({
            "summary": {k: s[k] for k in ("revenue", "count", "avg_ticket", "canceled", "revenue_delta", "by_channel")},
            "daily": services.daily_revenue(start, end),
            "top_products": services.top_products(start, end),
            "orders": services.orders_overview(),
        })


class AgentAskView(APIView):
    """POST {message, conversation?} → resposta do orquestrador do agente (docs/AGENTE.md)."""

    permission_classes = [IsStaffNotConnector]

    def post(self, request):
        from apps.agents.orquestrador import SessaoInvalida, processar

        text = (request.data.get("message") or "").strip()[:1000]
        if not text:
            return Response({"detail": "Mensagem vazia."}, status=400)
        try:
            r = processar(usuario=request.user, texto=text, sessao_id=request.data.get("conversation"))
        except SessaoInvalida as exc:
            return Response({"detail": str(exc)}, status=404)
        return Response({"answer": r["resposta"], "conversation": r["sessao_id"], "provider": r["provedor"],
                         "steps": r["passos"],
                         "proposals": [{"id": p.id, "tipo": p.tipo, "resumo": p.resumo, "status": p.status} for p in r["propostas"]]})
