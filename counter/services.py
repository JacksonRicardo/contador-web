from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from activities.models import Activity
from activities.access import available_activities
from .models import CountEvent, DailyCount


@transaction.atomic
def register(activity_id, user, delta, operation_id):
    if not user.has_perm("counter.register_count"):
        raise PermissionDenied
    if delta not in (-1, 1):
        raise ValidationError("Operação inválida.")
    # O UPDATE obtém o bloqueio de escrita também no SQLite, antes das leituras.
    if not Activity.objects.filter(pk=activity_id, active=True).update(active=True):
        raise ValidationError("Esta atividade está inativa ou não existe.")
    if not available_activities(user).filter(pk=activity_id).exists():
        raise PermissionDenied("Você não está atribuído a esta atividade.")
    timestamp = timezone.now()
    date = timezone.localdate(timestamp)
    daily, _ = DailyCount.objects.get_or_create(activity_id=activity_id, date=date)
    previous = CountEvent.objects.filter(operation_id=operation_id).first()
    if previous:
        if (previous.user_id, previous.activity_id, previous.delta) != (user.pk, activity_id, delta):
            raise ValidationError("Identificador de operação já utilizado.")
        return daily.total
    original = None
    if delta == -1:
        original = CountEvent.objects.filter(
            activity_id=activity_id, user=user, date=date, delta=1, correction__isnull=True,
        ).first()
        if original is None or daily.total == 0:
            raise ValidationError("Você não possui contagens de hoje para desfazer nesta atividade.")
    DailyCount.objects.filter(pk=daily.pk).update(total=F("total") + delta)
    CountEvent.objects.create(
        activity_id=activity_id, user=user, date=date, delta=delta,
        operation_id=operation_id, correction_of=original, created_at=timestamp,
    )
    daily.refresh_from_db(fields=["total"])
    return daily.total
