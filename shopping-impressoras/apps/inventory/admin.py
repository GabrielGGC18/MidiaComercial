from django.contrib import admin

from .models import InventorySnapshot, Location, StockReservation

admin.site.register(Location)


@admin.register(InventorySnapshot)
class SnapshotAdmin(admin.ModelAdmin):
    list_display = ["product", "location", "quantity", "source_as_of", "received_at"]
    list_filter = ["location"]
    search_fields = ["product__sku", "product__name"]


@admin.register(StockReservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ["order", "product", "quantity", "status", "expires_at"]
    list_filter = ["status"]
