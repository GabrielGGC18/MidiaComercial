from django.contrib import admin

from .models import ExternalProductMapping, IntegrationBatch, IntegrationRun, SyncCheckpoint


@admin.register(IntegrationRun)
class RunAdmin(admin.ModelAdmin):
    list_display = ["entity", "adapter", "trigger", "status", "started_at", "finished_at"]
    list_filter = ["entity", "status", "adapter"]


admin.site.register([ExternalProductMapping, IntegrationBatch, SyncCheckpoint])
