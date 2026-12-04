from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Prepara as atividades e solicita a criação do primeiro administrador, se necessário."

    def handle(self, *args, **options):
        if not get_user_model().objects.filter(is_superuser=True).exists():
            call_command("seed_activities")
            self.stdout.write("Crie o primeiro administrador. A senha não aparece durante a digitação.")
            call_command("createsuperuser")
