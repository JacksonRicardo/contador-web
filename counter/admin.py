from django.contrib import admin
from unfold.admin import ModelAdmin
from .models import CountEvent


@admin.register(CountEvent)
class CountEventAdmin(ModelAdmin):
    list_display = ["activity", "user", "operation_type", "created_at", "correction_of_id"]
    list_filter = ["activity", "delta", "date"]
    search_fields = ["user__username", "activity__name"]
    readonly_fields = [f.name for f in CountEvent._meta.fields]
    list_select_related = ["activity", "user"]

    @admin.display(description="Operação")
    def operation_type(self, obj):
        return "Participação" if obj.delta == 1 else "Correção"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
