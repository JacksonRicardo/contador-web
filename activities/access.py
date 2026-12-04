from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import Activity


def available_activities(user):
    activities = Activity.objects.filter(active=True)
    if user.has_perm("activities.change_activity"):
        return activities
    return activities.filter(operators=user)


def eligible_operators():
    return get_user_model().objects.filter(
        Q(groups__permissions__content_type__app_label="counter", groups__permissions__codename="register_count")
        | Q(user_permissions__content_type__app_label="counter", user_permissions__codename="register_count"),
        is_active=True, is_superuser=False,
    ).distinct().order_by("username")
