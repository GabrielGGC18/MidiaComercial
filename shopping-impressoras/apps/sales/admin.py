from django.contrib import admin

from .models import Sale, SaleItem


class ItemInline(admin.TabularInline):
    model = SaleItem
    extra = 0


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ["external_id", "sold_at", "status", "channel", "net_total", "order"]
    list_filter = ["status", "channel"]
    search_fields = ["external_id"]
    inlines = [ItemInline]
