from django.contrib import admin
from unfold.admin import ModelAdmin
from .access import eligible_operators
from .models import Activity


@admin.register(Activity)
class ActivityAdmin(ModelAdmin):
    list_display = ["name", "active", "responsible_operators"]
    list_filter = ["active"]
    search_fields = ["name"]
    filter_horizontal = ["operators"]
    change_form_show_cancel_button = True
    fieldsets = (
        ("Dados da atividade", {"fields": ("name", "description", "active")}),
        ("Operadores responsáveis", {"fields": ("operators",)}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("operators")

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "operators":
            kwargs["queryset"] = eligible_operators()
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    @admin.display(description="Operadores responsáveis")
    def responsible_operators(self, obj):
        return ", ".join(operator.get_username() for operator in obj.operators.all()) or "Nenhum atribuído"

    def has_delete_permission(self, request, obj=None):
        return False
