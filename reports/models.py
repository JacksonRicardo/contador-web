from counter.models import CountEvent


class Dashboard(CountEvent):
    """Reutiliza a tabela de eventos somente para definir permissões de relatórios."""

    class Meta:
        proxy = True
        default_permissions = ()
        permissions = [
            ("view_dashboard", "Pode visualizar o dashboard"),
            ("export_reports", "Pode exportar relatórios"),
        ]
