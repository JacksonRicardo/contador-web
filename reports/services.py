from django.db.models import Count
from django.db.models.functions import ExtractHour
from django.utils import timezone

from activities.models import Activity
from counter.models import CountEvent

SHIFTS = [("Manhã", "06h às 11h59"), ("Tarde", "12h às 17h59"), ("Noite", "18h às 05h59")]
SHIFT_HOURS = [range(6, 12), range(12, 18), list(range(18, 24)) + list(range(6))]


def report_data(start, end, activity=None):
    audit = CountEvent.objects.filter(date__range=(start, end))
    if activity:
        audit = audit.filter(activity=activity)
    valid = audit.filter(delta=1, correction__isnull=True).order_by()
    # Uma única agregação mantém os totais do gráfico e das atividades coerentes.
    buckets = valid.annotate(hour=ExtractHour("created_at", tzinfo=timezone.get_current_timezone())) \
        .values("hour", "activity_id").annotate(total=Count("pk"))
    by_hour, by_activity = {}, {}
    for bucket in buckets:
        hour, activity_id, count = bucket["hour"], bucket["activity_id"], bucket["total"]
        by_hour[hour] = by_hour.get(hour, 0) + count
        by_activity[activity_id] = by_activity.get(activity_id, 0) + count
    hours = [{"label": f"{h:02d}h", "total": by_hour.get(h, 0)} for h in range(24)]
    shift_totals = [sum(by_hour.get(h, 0) for h in indices) for indices in SHIFT_HOURS]
    shifts = [{"name": name, "range": span, "total": total} for (name, span), total in zip(SHIFTS, shift_totals)]
    for shift, indices in zip(shifts, SHIFT_HOURS):
        peak = max(by_hour.get(h, 0) for h in indices)
        shift["peak_total"] = peak
        shift["peak_hour"] = ", ".join(f"{h:02d}h" for h in indices if by_hour.get(h, 0) == peak) if peak else "Sem registros"
    activity_query = Activity.objects.filter(pk=activity.pk) if activity else Activity.objects.all()
    activities = sorted(
        [{"activity_id": a.pk, "activity__name": a.name, "total": by_activity.get(a.pk, 0)} for a in activity_query],
        key=lambda a: (-a["total"], a["activity__name"]),
    )
    total = sum(shift_totals)
    peak = max(by_hour.values(), default=0)
    for hour in hours:
        hour["percent"] = round(hour["total"] / peak * 100) if peak else 0
    peak_shift = max(shift_totals)
    return {
        "start": start, "end": end, "selected_activity": activity,
        "total": total, "shifts": shifts, "hours": hours, "activities": activities,
        "peak_hour": ", ".join(h["label"] for h in hours if h["total"] == peak) if peak else "Sem registros",
        "peak_total": peak,
        "peak_shift": ", ".join(s["name"] for s in shifts if s["total"] == peak_shift) if total else "Sem registros",
        "corrections": audit.filter(delta=-1).count(),
        "audit": audit.select_related("activity", "user"),
    }
