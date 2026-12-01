from django.urls import path

from apps.dashboard import api as dash_api
from apps.integrations.api import views as integ

urlpatterns = [
    path("catalog/products/", dash_api.PublicProductsView.as_view(), name="api-products"),
    path("admin/inventory/", dash_api.InventoryView.as_view()),
    path("admin/sales/", dash_api.SalesView.as_view()),
    path("admin/orders/", dash_api.OrdersView.as_view()),
    path("admin/orders/<int:pk>/reconcile/", dash_api.ReconcileOrderView.as_view()),
    path("admin/dashboard/", dash_api.DashboardView.as_view()),
    path("agent/ask/", dash_api.AgentAskView.as_view()),
    path("integrations/sisprinter/status/", integ.StatusView.as_view()),
    path("integrations/sisprinter/runs/", integ.RunsView.as_view()),
    path("integrations/sisprinter/sync/", integ.SyncView.as_view()),
    path("integrations/sisprinter/batches/", integ.BatchIngestView.as_view()),
]
