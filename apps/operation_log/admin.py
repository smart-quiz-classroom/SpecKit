from django.contrib import admin

from apps.operation_log.models import OperationLog


@admin.register(OperationLog)
class OperationLogAdmin(admin.ModelAdmin):
    """Read-only audit view: records are written by the application only."""

    list_display = ("occurred_at", "operation", "actor", "activity")
    list_filter = ("operation",)
    search_fields = ("actor__username", "activity__title")
    readonly_fields = ("occurred_at", "operation", "actor", "activity", "details")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
