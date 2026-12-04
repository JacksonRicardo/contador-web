from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin, UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm as UnfoldUserChangeForm, UserCreationForm

from axes.admin import (
    AccessAttemptAdmin as BaseAccessAttemptAdmin,
    AccessFailureLogAdmin as BaseAccessFailureLogAdmin,
    AccessLogAdmin as BaseAccessLogAdmin,
)
from axes.models import AccessAttempt, AccessFailureLog, AccessLog


admin.site.unregister(User)
admin.site.unregister(Group)


class UserChangeForm(UnfoldUserChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password"].help_text = format_html(
            'A senha atual não é exibida. Para definir outra, acesse <a class="text-primary-600" href="{}">alterar senha</a>.',
            "../password/",
        )
        guidance = {
            "groups": ("Perfis de acesso", "Escolha Operadores para contagem ou Administradores para gestão."),
            "is_staff": ("Acesso ao painel administrativo", "Permite entrar neste painel. As ações disponíveis dependem das permissões do perfil."),
            "is_superuser": ("Acesso total (superusuário)", "Concede todas as permissões. Reserve para quem administra o sistema."),
            "is_active": ("Ativo", "Desmarque para bloquear o acesso deste usuário sem apagar o histórico."),
        }
        for name, (label, help_text) in guidance.items():
            if name in self.fields:
                self.fields[name].label = label
                self.fields[name].help_text = help_text


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    list_display = ["username", "first_name", "last_name", "access_profiles", "is_active", "is_staff"]
    readonly_fields = ["assigned_activity_names", "last_login", "date_joined"]
    fieldsets = (
        ("Dados de acesso", {"fields": ("username", "password")}),
        ("Dados pessoais", {"fields": ("first_name", "last_name", "email")}),
        ("Perfil de acesso", {
            "fields": ("is_active", "groups", "is_staff", "is_superuser"),
            "description": "Operadores registram nas atividades atribuídas. Administradores usam as telas de gestão. O acesso a este painel é autorizado separadamente.",
        }),
        ("Atividades atribuídas", {
            "fields": ("assigned_activity_names",),
            "description": "Para atribuir ou remover atividades, abra Atividades e responsáveis e edite os operadores da atividade.",
        }),
        ("Permissões avançadas", {"fields": ("user_permissions",), "classes": ("collapse",)}),
        ("Datas de acesso", {"fields": ("last_login", "date_joined"), "classes": ("collapse",)}),
    )
    change_form_show_cancel_button = True

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("groups", "assigned_activities")

    @admin.display(description="Perfil de acesso")
    def access_profiles(self, obj):
        return "Superusuário" if obj.is_superuser else ", ".join(group.name for group in obj.groups.all()) or "Sem perfil"

    @admin.display(description="Atividades")
    def assigned_activity_names(self, obj):
        if obj.has_perm("activities.change_activity"):
            return "Todas as atividades (acesso de administrador)."
        return ", ".join(activity.name for activity in obj.assigned_activities.all()) or "Nenhuma atividade atribuída."


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    change_form_show_cancel_button = True


# Mantém os recursos e permissões do Axes usando os formulários do Unfold.
class AccessAttemptAdmin(BaseAccessAttemptAdmin, ModelAdmin):
    pass


class AccessLogAdmin(BaseAccessLogAdmin, ModelAdmin):
    pass


class AccessFailureLogAdmin(BaseAccessFailureLogAdmin, ModelAdmin):
    pass


for model, model_admin in (
    (AccessAttempt, AccessAttemptAdmin), (AccessLog, AccessLogAdmin), (AccessFailureLog, AccessFailureLogAdmin),
):
    if admin.site.is_registered(model):
        admin.site.unregister(model)
        admin.site.register(model, model_admin)
