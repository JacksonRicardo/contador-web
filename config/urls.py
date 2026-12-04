from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from .views import AccountPasswordChangeView

admin.site.site_header = "ContaFluxo · Administração"
admin.site.site_title = "ContaFluxo"
admin.site.index_title = "Visão geral"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("entrar/", auth_views.LoginView.as_view(redirect_authenticated_user=True), name="login"),
    path("sair/", auth_views.LogoutView.as_view(), name="logout"),
    path("senha/", AccountPasswordChangeView.as_view(), name="password_change"),
    path("atividades/", include("activities.urls")),
    path("relatorios/", include("reports.urls")),
    path("", include("counter.urls")),
]
