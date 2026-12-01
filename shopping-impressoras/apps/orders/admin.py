from django.contrib import admin

from .models import Order, OrderItem


class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["number", "customer_name", "status", "payment_status", "total", "erp_reference", "created_at"]
    list_filter = ["status", "payment_status"]
    search_fields = ["number", "customer_name", "erp_reference"]
    inlines = [ItemInline]
