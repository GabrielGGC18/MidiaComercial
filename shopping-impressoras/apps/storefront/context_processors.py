from django.conf import settings

from apps.catalog.models import Category

from .cart import Cart


def store(request):
    return {
        "STORE": settings.STORE,
        "nav_categories": Category.objects.all(),
        "cart_count": Cart(request).count if hasattr(request, "session") else 0,
        "SISPRINTER_IS_MOCK": settings.SISPRINTER["ADAPTER"] == "mock",
        "pending_count": _pending(request),
    }


def _pending(request):
    user = getattr(request, "user", None)
    if not (user and user.is_staff and request.path.startswith("/painel")):
        return 0
    from apps.orders.models import Order

    return Order.objects.filter(status=Order.Status.PENDING).count()
