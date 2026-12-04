from io import StringIO
from datetime import timedelta
from unittest.mock import patch
from importlib import import_module
from types import SimpleNamespace

from django.contrib.auth.models import Group, Permission, User
from django.apps import apps
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from counter.models import CountEvent, DailyCount
from .models import Activity
from .forms import ActivityForm


class ActivityDeletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user("gestor")
        cls.manager.groups.add(Group.objects.get(name="Administradores"))
        cls.operator = User.objects.create_user("operador")
        cls.operator.groups.add(Group.objects.get(name="Operadores"))
        cls.activity = Activity.objects.create(name="Quadra")

    def setUp(self):
        self.url = reverse("activities:delete", args=[self.activity.pk])
        self.client.force_login(self.manager)

    def test_confirmation_cancel_and_deletion(self):
        index = self.client.get(reverse("activities:index"))
        self.assertContains(index, self.url)
        confirmation = self.client.get(self.url)
        self.assertContains(index, 'id="delete-activity-dialog"')
        self.assertContains(index, "Esta ação não pode ser desfeita.")
        self.assertContains(confirmation, "Sim, excluir atividade")
        self.assertContains(confirmation, reverse("activities:index"))
        self.assertTrue(Activity.objects.filter(pk=self.activity.pk).exists())
        response = self.client.post(self.url, follow=True)
        self.assertContains(response, "Atividade e histórico de contagens excluídos.")
        self.assertFalse(Activity.objects.filter(pk=self.activity.pk).exists())
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_only_users_with_delete_permission_can_delete(self):
        viewer = User.objects.create_user("consulta")
        viewer.user_permissions.add(Permission.objects.get(codename="view_activity"))
        self.client.force_login(viewer)
        self.assertNotContains(self.client.get(reverse("activities:index")), self.url)
        for user in (viewer, self.operator):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
            self.assertEqual(self.client.post(self.url).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.assertTrue(Activity.objects.filter(pk=self.activity.pk).exists())

    def test_csrf_required_and_unsupported_methods_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.manager)
        self.assertEqual(client.post(self.url).status_code, 403)
        self.assertEqual(self.client.delete(self.url).status_code, 405)
        client.get(self.url)
        token = client.cookies["csrftoken"].value
        self.assertEqual(client.post(self.url, {"csrfmiddlewaretoken": token}).status_code, 302)
        self.assertFalse(Activity.objects.filter(pk=self.activity.pk).exists())

    def test_deletes_history_created_even_after_confirmation(self):
        self.assertContains(self.client.get(self.url), "Sim, excluir atividade")
        event = CountEvent.objects.create(
            activity=self.activity, user=self.operator, date=timezone.localdate(), delta=1,
        )
        response = self.client.post(self.url, follow=True)
        self.assertContains(response, "Atividade e histórico de contagens excluídos.")
        self.assertFalse(Activity.objects.filter(pk=self.activity.pk).exists())
        self.assertFalse(CountEvent.objects.filter(pk=event.pk).exists())

    def test_deletes_all_days_and_corrections_without_affecting_other_activities(self):
        today = timezone.localdate()
        for day in (today - timedelta(days=1), today):
            DailyCount.objects.create(activity=self.activity, date=day, total=0)
            original = CountEvent.objects.create(activity=self.activity, user=self.operator, date=day, delta=1)
            CountEvent.objects.create(activity=self.activity, user=self.operator, date=day, delta=-1, correction_of=original)
        other = Activity.objects.create(name="Piscina")
        daily = DailyCount.objects.create(activity=other, date=today, total=1)
        event = CountEvent.objects.create(activity=other, user=self.operator, date=today, delta=1)
        confirmation = self.client.get(self.url)
        self.assertContains(confirmation, "Sim, excluir atividade")
        self.assertContains(confirmation, "todo o histórico de contagens")
        self.assertEqual(CountEvent.objects.filter(activity=self.activity).count(), 4)
        self.assertRedirects(self.client.post(self.url), reverse("activities:index"))
        self.assertFalse(Activity.objects.filter(pk=self.activity.pk).exists())
        self.assertFalse(DailyCount.objects.filter(activity_id=self.activity.pk).exists())
        self.assertFalse(CountEvent.objects.filter(activity_id=self.activity.pk).exists())
        self.assertTrue(Activity.objects.filter(pk=other.pk).exists())
        self.assertTrue(DailyCount.objects.filter(pk=daily.pk).exists())
        self.assertTrue(CountEvent.objects.filter(pk=event.pk).exists())

    def test_failed_deletion_rolls_back_activity_and_history(self):
        daily = DailyCount.objects.create(activity=self.activity, date=timezone.localdate(), total=1)
        event = CountEvent.objects.create(activity=self.activity, user=self.operator, date=timezone.localdate(), delta=1)
        with patch.object(Activity, "delete", side_effect=RuntimeError("Falha de teste")):
            with self.assertRaises(RuntimeError):
                self.client.post(self.url)
        self.activity.refresh_from_db()
        self.assertTrue(self.activity.active)
        self.assertTrue(DailyCount.objects.filter(pk=daily.pk).exists())
        self.assertTrue(CountEvent.objects.filter(pk=event.pk).exists())

    def test_startup_does_not_recreate_deleted_initial_activity(self):
        User.objects.create_superuser("admin", password="Temporary-Test-Password-925!")
        call_command("seed_activities", stdout=StringIO())
        park = Activity.objects.get(name="Parquinho")
        self.client.post(reverse("activities:delete", args=[park.pk]))
        call_command("setup_local", stdout=StringIO())
        self.assertFalse(Activity.objects.filter(name="Parquinho").exists())


class ActivityAssignmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user("gestor")
        cls.manager.groups.add(Group.objects.get(name="Administradores"))
        cls.operator = User.objects.create_user("operador")
        cls.operator.groups.add(Group.objects.get(name="Operadores"))
        cls.other = User.objects.create_user("apoio")
        cls.other.groups.add(Group.objects.get(name="Operadores"))
        cls.viewer = User.objects.create_user("sem_permissao")

    def setUp(self):
        self.client.force_login(self.manager)

    def test_manager_can_assign_multiple_operators_and_remove_assignments(self):
        self.client.post(reverse("activities:create"), {
            "name": "Quadra", "active": "on", "operators": [self.operator.pk, self.other.pk],
        })
        activity = Activity.objects.get(name="Quadra")
        self.assertCountEqual(activity.operators.all(), [self.operator, self.other])
        page = self.client.get(reverse("activities:edit", args=[activity.pk]))
        self.assertContains(page, "Operadores responsáveis")
        self.assertCountEqual(page.context["form"].initial["operators"], [self.operator, self.other])
        self.client.post(reverse("activities:edit", args=[activity.pk]), {"name": "Quadra", "active": "on"})
        self.assertFalse(activity.operators.exists())

    def test_one_operator_can_be_assigned_to_multiple_activities(self):
        for name in ("Quadra", "Piscina"):
            self.client.post(reverse("activities:create"), {"name": name, "active": "on", "operators": [self.operator.pk]})
        self.assertEqual(self.operator.assigned_activities.count(), 2)

    def test_operator_cannot_self_assign_and_ineligible_users_are_rejected(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.client.post(reverse("activities:create"), {
            "name": "Quadra", "operators": [self.operator.pk],
        }).status_code, 403)
        self.client.force_login(self.manager)
        response = self.client.post(reverse("activities:create"), {"name": "Quadra", "operators": [self.viewer.pk]})
        self.assertTrue(response.context["form"].errors["operators"])
        self.assertFalse(Activity.objects.exists())

    def test_direct_count_permission_is_supported(self):
        self.viewer.user_permissions.add(Permission.objects.get(codename="register_count"))
        self.assertIn(self.viewer, ActivityForm().fields["operators"].queryset)

    def test_migration_preserves_existing_operator_access_without_changing_counts(self):
        activity = Activity.objects.create(name="Existente")
        inactive = User.objects.create_user("inativo", is_active=False)
        inactive.groups.add(Group.objects.get(name="Operadores"))
        daily = DailyCount.objects.create(activity=activity, date=timezone.localdate(), total=3)
        migration = import_module("activities.migrations.0002_activity_operators")
        migration.preserve_existing_access(apps, SimpleNamespace(connection=connection))
        self.assertTrue(activity.operators.filter(pk=self.operator.pk).exists())
        self.assertTrue(activity.operators.filter(pk=self.other.pk).exists())
        self.assertFalse(activity.operators.filter(pk=self.viewer.pk).exists())
        self.assertFalse(activity.operators.filter(pk=inactive.pk).exists())
        daily.refresh_from_db()
        self.assertEqual(daily.total, 3)
