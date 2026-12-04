from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .forms import ActivityForm
from .models import Activity


@login_required
@permission_required("activities.view_activity", raise_exception=True)
@never_cache
def index(request):
    return render(request, "activities/index.html", {"activities": Activity.objects.prefetch_related("operators")})


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def edit(request, pk=None):
    permission = "activities.change_activity" if pk else "activities.add_activity"
    if not request.user.has_perm(permission):
        raise PermissionDenied
    activity = get_object_or_404(Activity, pk=pk) if pk else None
    form = ActivityForm(request.POST or None, instance=activity)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, "Atividade salva.")
        return redirect("activities:index")
    return render(request, "activities/form.html", {"form": form, "activity": activity})


@login_required
@permission_required("activities.delete_activity", raise_exception=True)
@never_cache
@require_http_methods(["GET", "POST"])
def delete(request, pk):
    activity = get_object_or_404(Activity, pk=pk)
    if request.method == "POST":
        with transaction.atomic():
            # Obtém o mesmo bloqueio de escrita usado pelo contador antes de apagar.
            Activity.objects.filter(pk=activity.pk).update(active=False)
            # As correções protegem seus eventos originais: remova-as primeiro.
            activity.countevent_set.filter(delta=-1).delete()
            activity.countevent_set.all().delete()
            activity.dailycount_set.all().delete()
            activity.delete()
        messages.success(request, "Atividade e histórico de contagens excluídos.")
        return redirect("activities:index")
    return render(request, "activities/confirm_delete.html", {"activity": activity})
