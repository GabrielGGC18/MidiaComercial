from django.urls import path

from . import views

app_name = "store"
urlpatterns = [
    path("", views.home, name="home"),
    path("produtos/", views.catalog, name="catalog"),
    path("categoria/<slug:category>/", views.catalog, name="category"),
    path("produto/<slug:slug>/", views.product_detail, name="product"),
    path("aluguel/", views.rental, name="rental"),
    path("aluguel/<slug:slug>/", views.rental, name="rental_plan"),
    path("carrinho/", views.cart, name="cart"),
    path("carrinho/adicionar/<int:product_id>/", views.cart_add, name="cart_add"),
    path("carrinho/atualizar/<int:product_id>/", views.cart_update, name="cart_update"),
    path("finalizar/", views.checkout, name="checkout"),
    path("pedido/<str:token>/", views.order_status, name="order"),
]
