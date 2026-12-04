from django.apps import AppConfig


class ReportsConfig(AppConfig):
    name = "reports"
    verbose_name = "Relatórios"

    def ready(self):
        from django.db.models.signals import post_migrate
        from .permissions import create_roles
        post_migrate.connect(create_roles, sender=self, dispatch_uid="reports.roles")
