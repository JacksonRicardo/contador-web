from django.conf import settings
from django.db import models


class Activity(models.Model):
    name = models.CharField("nome", max_length=80, unique=True)
    description = models.CharField("descrição", max_length=180, blank=True)
    active = models.BooleanField("ativa", default=True)
    operators = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="assigned_activities",
        verbose_name="operadores responsáveis",
        help_text="Marque quem pode registrar nesta atividade. Administradores têm acesso a todas as atividades.",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "atividade"
        verbose_name_plural = "atividades"

    def __str__(self):
        return self.name
