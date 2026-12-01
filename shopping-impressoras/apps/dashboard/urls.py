from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "panel"
urlpatterns = [
    path("entrar/", views.LoginView.as_view(), name="login"),
    path("sair/", LogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    path("pedidos/", views.orders, name="orders"),
    path("pedidos/<int:pk>/", views.order_detail, name="order"),
    path("pedidos/<int:pk>/<str:action>/", views.order_action, name="order_action"),
    path("aluguel/", views.rental_leads, name="rental_leads"),
    path("estoque/", views.inventory, name="inventory"),
    path("vendas/", views.sales, name="sales"),
    path("produtos/", views.products, name="products"),
    path("produtos/<int:pk>/", views.product_edit, name="product"),
    path("integracao/", views.integration, name="integration"),
    path("integracao/sincronizar/", views.integration_sync, name="integration_sync"),
    path("assistente/", views.agent, name="agent"),
    path("assistente/perguntar/", views.agent_ask, name="agent_ask"),
    path("assistente/proposta/<int:pk>/<str:action>/", views.agent_decide, name="agent_decide"),
    path("relatorios/vendas.<str:fmt>", views.report_sales, name="report_sales"),
]
