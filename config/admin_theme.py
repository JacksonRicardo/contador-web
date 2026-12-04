from django.templatetags.static import static
from django.urls import reverse_lazy


UNFOLD = {
    "SITE_TITLE": "ContaFluxo · Administração",
    "SITE_HEADER": "ContaFluxo",
    "SITE_SUBHEADER": "Administração",
    "SITE_SYMBOL": "add_chart",
    "SITE_URL": reverse_lazy("counter:index"),
    "THEME": "light",
    "SHOW_BACK_BUTTON": True,
    "BORDER_RADIUS": "8px",
    "STYLES": [lambda request: static("css/admin.css")],
    "DASHBOARD_CALLBACK": "config.admin_theme.dashboard_callback",
    "COLORS": {
        "primary": {
            "50": "#f0f8f5", "100": "#e8f2ed", "200": "#c9e4d9", "300": "#9fcdbb",
            "400": "#6bae96", "500": "#348974", "600": "#165e58", "700": "#14504b",
            "800": "#123e3b", "900": "#103632", "950": "#09211f",
        },
    },
    "SIDEBAR": {
        "show_search": False,
        "show_all_applications": False,
        "navigation": [
            {
                "title": "Operação",
                "items": [
                    {"title": "Visão geral", "icon": "dashboard", "link": reverse_lazy("admin:index")},
                    {"title": "Atividades e responsáveis", "icon": "attractions", "link": reverse_lazy("admin:activities_activity_changelist"),
                     "permission": lambda request: request.user.has_perm("activities.view_activity")},
                    {"title": "Histórico de contagens", "icon": "history", "link": reverse_lazy("admin:counter_countevent_changelist"),
                     "permission": lambda request: request.user.has_perm("counter.view_countevent")},
                    {"title": "Relatório geral", "icon": "bar_chart", "link": reverse_lazy("reports:dashboard"),
                     "permission": lambda request: request.user.has_perm("reports.view_dashboard")},
                    {"title": "Abrir contador", "icon": "add_circle", "link": reverse_lazy("counter:index"), "active": False,
                     "permission": lambda request: request.user.has_perm("counter.register_count")},
                ],
            },
            {
                "title": "Equipe",
                "separator": True,
                "items": [
                    {"title": "Usuários", "icon": "group", "link": reverse_lazy("admin:auth_user_changelist"),
                     "permission": lambda request: request.user.has_perm("auth.view_user")},
                    {"title": "Perfis de acesso", "icon": "manage_accounts", "link": reverse_lazy("admin:auth_group_changelist"),
                     "permission": lambda request: request.user.has_perm("auth.view_group")},
                ],
            },
            {
                "title": "Segurança",
                "separator": True,
                "collapsible": True,
                "items": [
                    {"title": "Tentativas e bloqueios", "icon": "lock", "link": reverse_lazy("admin:axes_accessattempt_changelist"),
                     "permission": lambda request: request.user.has_perm("axes.view_accessattempt")},
                    {"title": "Histórico de acessos", "icon": "login", "link": reverse_lazy("admin:axes_accesslog_changelist"),
                     "permission": lambda request: request.user.has_perm("axes.view_accesslog")},
                    {"title": "Falhas de acesso", "icon": "shield", "link": reverse_lazy("admin:axes_accessfailurelog_changelist"),
                     "permission": lambda request: request.user.has_perm("axes.view_accessfailurelog")},
                ],
            },
        ],
    },
}


def dashboard_callback(request, context):
    from django.contrib.auth import get_user_model
    from django.utils import timezone

    from activities.models import Activity
    from counter.models import CountEvent

    shortcuts = [
        ("Usuários", "Cadastre a equipe e defina os perfis de acesso.", "group", "admin:auth_user_changelist", "auth.view_user"),
        ("Atividades e responsáveis", "Organize as atividades e atribua os operadores.", "attractions", "admin:activities_activity_changelist", "activities.view_activity"),
        ("Relatório geral", "Consulte todas as atividades e exporte os resultados.", "bar_chart", "reports:dashboard", "reports.view_dashboard"),
        ("Histórico de contagens", "Confira quem registrou cada participação e correção.", "history", "admin:counter_countevent_changelist", "counter.view_countevent"),
    ]
    context["admin_shortcuts"] = [
        {"title": title, "description": description, "icon": icon, "url": reverse_lazy(url)}
        for title, description, icon, url, permission in shortcuts if request.user.has_perm(permission)
    ]
    stats = []
    if request.user.has_perm("reports.view_dashboard"):
        stats.append({"label": "Participações hoje", "value": CountEvent.objects.filter(
            date=timezone.localdate(), delta=1, correction__isnull=True,
        ).count()})
    if request.user.has_perm("activities.view_activity"):
        stats.append({"label": "Atividades ativas", "value": Activity.objects.filter(active=True).count()})
    if request.user.has_perm("auth.view_user"):
        stats.append({"label": "Usuários ativos", "value": get_user_model().objects.filter(is_active=True).count()})
    context["admin_stats"] = stats
    return context
