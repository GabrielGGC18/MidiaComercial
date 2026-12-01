from django.contrib import admin

from .models import Category, Product, RentalLead, RentalPlan


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "order"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "brand", "erp_price", "web_price", "category", "published", "active"]
    list_filter = ["category", "published", "active", "brand"]
    search_fields = ["sku", "name", "barcode"]
    readonly_fields = [*Product.ERP_OWNED_FIELDS, "erp_synced_at"]  # dono: ERP


@admin.register(RentalPlan)
class RentalPlanAdmin(admin.ModelAdmin):
    list_display = ["name", "monthly_price", "pages_included", "color", "highlighted", "active"]
    prepopulated_fields = {"slug": ["name"]}


@admin.register(RentalLead)
class RentalLeadAdmin(admin.ModelAdmin):
    list_display = ["name", "company", "plan", "monthly_pages", "status", "created_at"]
    list_filter = ["status", "plan"]
