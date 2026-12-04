import uuid

from django.contrib.auth.models import Group, Permission, User
from django.test import TestCase
from django.urls import reverse

from activities.models import Activity
from counter.models import CountEvent
from counter.services import register


class AdminIntegrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser("admin", password="Temporary-Test-Password-953!")
        cls.operator = User.objects.create_user("operador")
        cls.operator.groups.add(Group.objects.get(name="Operadores"))
        cls.activity = Activity.objects.create(name="Buggy VR")
        cls.activity.operators.add(cls.operator)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_admin_pages_render_with_user_group_and_security_integrations(self):
        event_id = self.add_event()
        urls = [
            reverse("admin:index"), reverse("admin:auth_user_changelist"), reverse("admin:auth_user_add"),
            reverse("admin:auth_user_change", args=[self.operator.pk]),
            reverse("admin:auth_user_password_change", args=[self.operator.pk]),
            reverse("admin:auth_group_change", args=[Group.objects.get(name="Operadores").pk]),
            reverse("admin:activities_activity_change", args=[self.activity.pk]),
            reverse("admin:counter_countevent_changelist"), reverse("admin:counter_countevent_change", args=[event_id]),
            reverse("admin:axes_accessattempt_changelist"), reverse("admin:axes_accesslog_changelist"),
            reverse("admin:axes_accessfailurelog_changelist"),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def add_event(self):
        register(self.activity.pk, self.admin, 1, uuid.uuid4())
        return CountEvent.objects.latest("pk").pk

    def test_admin_creates_user_sets_operator_profile_and_assigns_activity(self):
        response = self.client.post(reverse("admin:auth_user_add"), {
            "username": "novo_operador", "usable_password": "true",
            "password1": "Temporary-New-Operator-953!", "password2": "Temporary-New-Operator-953!", "_save": "Salvar",
        })
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(username="novo_operador")
        self.assertTrue(user.check_password("Temporary-New-Operator-953!"))
        response = self.client.post(reverse("admin:auth_user_change", args=[user.pk]), {
            "username": user.username, "first_name": "Novo", "last_name": "Operador", "email": "",
            "is_active": "on", "groups": [Group.objects.get(name="Operadores").pk], "_save": "Salvar",
        })
        self.assertEqual(response.status_code, 302)
        response = self.client.post(reverse("admin:activities_activity_change", args=[self.activity.pk]), {
            "name": self.activity.name, "description": "", "active": "on", "operators": [user.pk], "_save": "Salvar",
        })
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(self.activity.operators.filter(pk=user.pk).exists())
        register(self.activity.pk, user, 1, uuid.uuid4())
        self.assertEqual(CountEvent.objects.filter(user=user).count(), 1)

    def test_counter_history_remains_read_only_in_admin(self):
        event_id = self.add_event()
        for url in (
            reverse("admin:counter_countevent_add"),
            reverse("admin:counter_countevent_change", args=[event_id]),
            reverse("admin:counter_countevent_delete", args=[event_id]),
            reverse("admin:activities_activity_delete", args=[self.activity.pk]),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.assertTrue(CountEvent.objects.filter(pk=event_id).exists())

    def test_admin_summary_discounts_corrections(self):
        self.add_event()
        register(self.activity.pk, self.admin, -1, uuid.uuid4())
        self.add_event()
        response = self.client.get(reverse("admin:index"))
        summary = {stat["label"]: stat["value"] for stat in response.context["admin_stats"]}
        self.assertEqual(summary["Participações hoje"], 1)

    def test_limited_staff_sees_only_permitted_shortcuts_and_summary(self):
        staff = User.objects.create_user("consulta", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_activity"))
        self.client.force_login(staff)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual([shortcut["title"] for shortcut in response.context["admin_shortcuts"]], ["Atividades e responsáveis"])
        self.assertEqual([stat["label"] for stat in response.context["admin_stats"]], ["Atividades ativas"])
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:activities_activity_changelist")).status_code, 200)

    def test_operator_cannot_enter_admin(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("admin:index"))
        self.assertRedirects(response, reverse("admin:login") + "?next=" + reverse("admin:index"))

    def test_user_view_permission_allows_consultation_without_editing(self):
        staff = User.objects.create_user("consulta_usuarios", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_user"))
        self.client.force_login(staff)
        url = reverse("admin:auth_user_change", args=[self.operator.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {"username": "alterado"}).status_code, 403)
