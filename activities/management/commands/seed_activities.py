from django.core.management.base import BaseCommand
from activities.models import Activity


class Command(BaseCommand):
    help = "Cadastra Parquinho e Piscina aquática sem alterar atividades existentes."

    def handle(self, *args, **options):
        for name, description in [
            ("Parquinho", "Diversão e brincadeiras para os pequenos."),
            ("Piscina aquática", "Acompanhe as participações na área aquática."),
        ]:
            Activity.objects.get_or_create(name=name, defaults={"description": description})
        self.stdout.write(self.style.SUCCESS("Atividades iniciais disponíveis."))
