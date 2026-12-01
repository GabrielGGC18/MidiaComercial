from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/v1/", include("config.api_urls")),
    path("painel/", include("apps.dashboard.urls", namespace="panel")),
    path("", include("apps.storefront.urls", namespace="store")),
]
