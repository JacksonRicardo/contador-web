import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class DailyCount(models.Model):
    activity = models.ForeignKey("activities.Activity", on_delete=models.PROTECT)
    date = models.DateField("data")
    total = models.PositiveIntegerField("total", default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["activity", "date"], name="unique_activity_day")]
        permissions = [("register_count", "Pode registrar e corrigir contagens")]


class CountEvent(models.Model):
    activity = models.ForeignKey("activities.Activity", on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField("horário", default=timezone.now, editable=False, db_index=True)
    date = models.DateField("dia da contagem", db_index=True)
    delta = models.SmallIntegerField("variação")
    operation_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    correction_of = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT, related_name="correction")

    class Meta:
        verbose_name = "registro de contagem"
        verbose_name_plural = "histórico de contagens"
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(delta__in=[-1, 1]), name="valid_delta"),
            models.CheckConstraint(
                condition=(models.Q(delta=1, correction_of__isnull=True) | models.Q(delta=-1, correction_of__isnull=False)),
                name="correction_has_original",
            ),
        ]
        indexes = [models.Index(fields=["activity", "date"])]
