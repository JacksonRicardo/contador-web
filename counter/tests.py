import uuid
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from .models import CountEvent, DailyCount
from .services import register


class CounterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = User.objects.create_user("operador", password="SenhaForte!9382")
        cls.operator.groups.add(Group.objects.get(name="Operadores"))
        cls.other = User.objects.create_user("outro")
        cls.other.groups.add(Group.objects.get(name="Operadores"))
        cls.activity = Activity.objects.create(name="Parquinho")
        cls.activity.operators.add(cls.operator, cls.other)

    def add(self, user=None, operation=None, delta=1):
        return register(self.activity.pk, user or self.operator, delta, operation or uuid.uuid4())

    def test_shared_total_and_own_undo_preserve_audit(self):
        self.assertEqual(self.add(), 1)
        self.assertEqual(self.add(self.other), 2)
        self.assertEqual(self.add(delta=-1), 1)
        self.assertEqual(CountEvent.objects.count(), 3)
        correction = CountEvent.objects.get(delta=-1)
        self.assertEqual(correction.correction_of.user, self.operator)
        with self.assertRaises(ValidationError):
            self.add(delta=-1)
        self.assertEqual(DailyCount.objects.get().total, 1)

    def test_zero_never_becomes_negative(self):
        with self.assertRaises(ValidationError):
            self.add(delta=-1)
        self.assertFalse(CountEvent.objects.exists())

    def test_duplicate_request_is_idempotent(self):
        operation = uuid.uuid4()
        self.add(operation=operation)
        self.assertEqual(self.add(operation=operation), 1)
        self.assertEqual(CountEvent.objects.count(), 1)
        with self.assertRaises(ValidationError):
            self.add(user=self.other, operation=operation)
        undo = uuid.uuid4()
        self.add(operation=undo, delta=-1)
        self.assertEqual(self.add(operation=undo, delta=-1), 0)
        self.assertEqual(CountEvent.objects.count(), 2)

    def test_inactive_activity_rejects_writes(self):
        Activity.objects.filter(pk=self.activity.pk).update(active=False)
        with self.assertRaises(ValidationError):
            self.add()
        self.assertFalse(CountEvent.objects.exists())

    def test_midnight_uses_brazilian_date_and_keeps_history(self):
        before = datetime(2026, 12, 4, 2, 59, tzinfo=dt_timezone.utc)
        with patch("counter.services.timezone.now", return_value=before):
            self.add()
        with patch("counter.services.timezone.now", return_value=before + timedelta(minutes=2)):
            self.assertEqual(self.add(), 1)
        self.assertEqual(list(DailyCount.objects.order_by("date").values_list("total", flat=True)), [1, 1])

    def test_csrf_post_only_and_permissions(self):
        url = reverse("counter:change", args=[self.activity.pk])
        self.assertEqual(self.client.get(reverse("counter:index")).status_code, 302)
        self.client.force_login(User.objects.create_user("sem_permissao"))
        self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(url).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.operator)
        self.assertEqual(csrf_client.post(url, {"delta": "1", "operation_id": uuid.uuid4()}).status_code, 403)
        self.assertFalse(CountEvent.objects.exists())

    def test_page_json_and_normal_form_work(self):
        self.client.force_login(self.operator)
        page = self.client.get(reverse("counter:index"))
        self.assertContains(page, "Parquinho")
        self.assertIn("no-store", page.headers["Cache-Control"])
        url = reverse("counter:change", args=[self.activity.pk])
        self.assertEqual(self.client.post(url, {"delta": "1", "operation_id": uuid.uuid4()}).status_code, 302)
        response = self.client.post(url, {"delta": "-1", "operation_id": uuid.uuid4()}, HTTP_ACCEPT="application/json")
        self.assertTrue(response.json()["ok"])
        snapshot = self.client.get(reverse("counter:snapshot")).json()
        self.assertEqual(snapshot["cards"][0]["total"], 0)

    def test_cannot_undo_previous_day(self):
        yesterday = timezone.now() - timedelta(days=1)
        with patch("counter.services.timezone.now", return_value=yesterday):
            self.add()
        with self.assertRaises(ValidationError):
            self.add(delta=-1)


class ActivityAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.operator = User.objects.create_user("operador")
        cls.operator.groups.add(Group.objects.get(name="Operadores"))
        cls.manager = User.objects.create_user("gestor")
        cls.manager.groups.add(Group.objects.get(name="Administradores"))
        cls.park = Activity.objects.create(name="Parquinho")
        cls.pool = Activity.objects.create(name="Piscina")
        cls.private = Activity.objects.create(name="Outra atividade")
        cls.paused = Activity.objects.create(name="Pausada", active=False)
        cls.park.operators.add(cls.operator)
        cls.pool.operators.add(cls.operator)
        cls.paused.operators.add(cls.operator)

    def setUp(self):
        self.client.force_login(self.operator)

    def test_focus_selection_is_remembered_and_only_one_counter_is_rendered(self):
        response = self.client.get(reverse("counter:index"), {"activity": self.pool.pk})
        self.assertEqual(response.context["selected_activity"], self.pool)
        self.assertEqual(len(response.context["cards"]), 1)
        self.assertEqual(response.context["activities"], [self.park, self.pool])
        self.assertContains(response, "Atividade em atendimento")
        self.assertNotContains(response, self.private.name)
        self.assertEqual(self.client.get(reverse("counter:index")).context["selected_activity"], self.pool)

    def test_single_activity_opens_directly_and_revoked_selection_falls_back(self):
        self.client.get(reverse("counter:index"), {"activity": self.pool.pk})
        self.pool.operators.clear()
        response = self.client.get(reverse("counter:index"), {"activity": self.pool.pk})
        self.assertEqual(response.context["selected_activity"], self.park)
        self.assertNotContains(response, 'id="activity-picker"')

    def test_snapshot_includes_only_assigned_active_activities_and_shared_totals(self):
        register(self.park.pk, self.manager, 1, uuid.uuid4())
        register(self.pool.pk, self.manager, 1, uuid.uuid4())
        register(self.private.pk, self.manager, 1, uuid.uuid4())
        snapshot = self.client.get(reverse("counter:snapshot")).json()
        self.assertEqual([c["id"] for c in snapshot["cards"]], [self.park.pk, self.pool.pk])
        self.assertEqual(snapshot["total"], 2)
        self.assertFalse(any(c["can_undo"] for c in snapshot["cards"]))

    def test_unassigned_operator_cannot_add_or_correct_through_service_or_http(self):
        register(self.private.pk, self.manager, 1, uuid.uuid4())
        for delta in (1, -1):
            with self.assertRaises(PermissionDenied):
                register(self.private.pk, self.operator, delta, uuid.uuid4())
            response = self.client.post(reverse("counter:change", args=[self.private.pk]),
                                        {"delta": delta, "operation_id": uuid.uuid4()}, HTTP_ACCEPT="application/json")
            self.assertEqual(response.status_code, 403)
        self.assertEqual(CountEvent.objects.count(), 1)
        self.assertEqual(DailyCount.objects.get().total, 1)

    def test_revoking_access_stops_subsequent_writes_and_keeps_history(self):
        register(self.park.pk, self.operator, 1, uuid.uuid4())
        self.park.operators.remove(self.operator)
        with self.assertRaises(PermissionDenied):
            register(self.park.pk, self.operator, -1, uuid.uuid4())
        self.assertEqual(CountEvent.objects.count(), 1)
        self.assertEqual(DailyCount.objects.get().total, 1)
        page = self.client.get(reverse("counter:index"), {"activity": self.park.pk})
        self.assertEqual(page.context["selected_activity"], self.pool)

    def test_no_assignment_shows_guidance_and_empty_snapshot(self):
        for activity in (self.park, self.pool, self.paused):
            activity.operators.clear()
        response = self.client.get(reverse("counter:index"))
        self.assertContains(response, "Peça ao administrador")
        self.assertEqual(response.context["cards"], [])
        self.assertEqual(self.client.get(reverse("counter:snapshot")).json()["cards"], [])

    def test_manager_sees_all_active_activities_without_assignment(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("counter:index"))
        self.assertEqual(len(response.context["activities"]), 3)
        self.assertTrue(response.context["all_activities"])
        self.assertContains(response, "Ver relatório geral")

    def test_normal_post_preserves_selected_activity(self):
        response = self.client.post(reverse("counter:change", args=[self.pool.pk]),
                                    {"delta": 1, "operation_id": uuid.uuid4()})
        self.assertRedirects(response, f"{reverse('counter:index')}?activity={self.pool.pk}")

    def test_invalid_or_unassigned_selection_safely_uses_first_available(self):
        for selection in ("invalid", "9999999999999999999999999999", self.private.pk):
            response = self.client.get(reverse("counter:index"), {"activity": selection})
            self.assertEqual(response.context["selected_activity"], self.park)
