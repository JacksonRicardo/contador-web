import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import OperationalError
from django.db.models import Count
from django.http import JsonResponse
from django.urls import reverse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from activities.access import available_activities
from .forms import CountForm
from .models import CountEvent, DailyCount
from .services import register


def cards_for(user):
    today = timezone.localdate()
    totals = dict(DailyCount.objects.filter(date=today).values_list("activity_id", "total"))
    own = dict(CountEvent.objects.filter(user=user, date=today, delta=1, correction__isnull=True)
               .order_by().values("activity_id").annotate(n=Count("pk")).values_list("activity_id", "n"))
    return [
        {"activity": activity, "total": totals.get(activity.pk, 0),
         "can_undo": bool(own.get(activity.pk)), "operation_id": uuid.uuid4()}
        for activity in available_activities(user)
    ]


@login_required
@permission_required("counter.register_count", raise_exception=True)
@never_cache
@require_GET
def index(request):
    cards = cards_for(request.user)
    preferred = str(request.GET.get("activity", request.session.get("counter_activity", "")))
    selected = next((card for card in cards if str(card["activity"].pk) == preferred), cards[0] if cards else None)
    if selected:
        request.session["counter_activity"] = selected["activity"].pk
    return render(request, "counter/index.html", {
        "cards": [selected] if selected else [], "activities": [card["activity"] for card in cards],
        "selected_activity": selected["activity"] if selected else None,
        "activity_ids": ",".join(str(card["activity"].pk) for card in cards),
        "total": sum(c["total"] for c in cards), "today": timezone.localdate(),
        "all_activities": request.user.has_perm("activities.change_activity"),
    })


@login_required
@permission_required("counter.register_count", raise_exception=True)
@never_cache
@require_GET
def snapshot(request):
    cards = cards_for(request.user)
    return JsonResponse({"date": timezone.localdate().isoformat(), "total": sum(c["total"] for c in cards), "cards": [
        {"id": c["activity"].pk, "total": c["total"], "can_undo": c["can_undo"]}
        for c in cards
    ]})


@login_required
@permission_required("counter.register_count", raise_exception=True)
@never_cache
@require_POST
def change(request, pk):
    form = CountForm(request.POST)
    error = "Operação inválida. Atualize a página e tente novamente."
    status = 400
    if form.is_valid():
        try:
            register(pk, request.user, **form.cleaned_data)
            if request.headers.get("Accept") == "application/json":
                return JsonResponse({"ok": True, "date": timezone.localdate().isoformat()})
            return redirect(f"{reverse('counter:index')}?activity={pk}")
        except PermissionDenied:
            error = "Você não está atribuído a esta atividade. Atualize a página para ver suas atividades."
            status = 403
        except ValidationError as exc:
            error = exc.messages[0]
        except OperationalError:
            error = "Banco ocupado. Atualize a página para conferir o total antes de tentar novamente."
            status = 503
    if request.headers.get("Accept") == "application/json":
        return JsonResponse({"error": error}, status=status)
    messages.error(request, error)
    return redirect(f"{reverse('counter:index')}?activity={pk}")
