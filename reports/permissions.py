from django.contrib.auth.models import Group, Permission


def create_roles(sender, **kwargs):
    operator, _ = Group.objects.get_or_create(name="Operadores")
    operator.permissions.add(Permission.objects.get(content_type__app_label="counter", codename="register_count"))
    manager, _ = Group.objects.get_or_create(name="Administradores")
    manager.permissions.add(*Permission.objects.filter(content_type__app_label="reports"))
    manager.permissions.add(*Permission.objects.filter(content_type__app_label="activities", codename__in=["view_activity", "add_activity", "change_activity", "delete_activity"]))
    manager.permissions.add(Permission.objects.get(content_type__app_label="counter", codename="register_count"))
