import uuid
from datetime import datetime, timedelta
from io import BytesIO
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from activities.models import Activity
from counter.models import CountEvent
from .forms import ReportFilterForm
from .services import report_data


class ReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user("gestor", password="SenhaForte!9382")
        cls.manager.groups.add(Group.objects.get(name="Administradores"))
        cls.operator = User.objects.create_user("operador")
        cls.operator.groups.add(Group.objects.get(name="Operadores"))
        cls.park = Activity.objects.create(name="Parquinho")
        cls.pool = Activity.objects.create(name="Piscina", active=False)
        cls.day = timezone.localdate()

    def event(self, hour, activity=None, delta=1, original=None):
        timestamp = datetime.combine(self.day, datetime.min.time(), tzinfo=ZoneInfo("America/Sao_Paulo")).replace(hour=hour)
        return CountEvent.objects.create(activity=activity or self.park, user=self.operator, date=self.day,
                                         delta=delta, correction_of=original, created_at=timestamp, operation_id=uuid.uuid4())

    def test_corrected_count_is_removed_from_original_hour(self):
        original = self.event(11)
        self.event(15, delta=-1, original=original)
        self.event(6)
        self.event(12)
        self.event(18)
        self.event(0)
        self.event(5, self.pool)
        data = report_data(self.day, self.day)
        self.assertEqual(data["total"], 5)
        self.assertEqual([s["total"] for s in data["shifts"]], [1, 1, 3])
        self.assertEqual(data["hours"][11]["total"], 0)
        self.assertEqual(data["hours"][15]["total"], 0)
        self.assertEqual(data["peak_shift"], "Noite")
        self.assertEqual(data["shifts"][0]["peak_hour"], "06h")
        self.assertEqual(data["shifts"][1]["peak_hour"], "12h")
        self.assertIn("05h", data["shifts"][2]["peak_hour"])
        self.assertEqual(data["corrections"], 1)
        self.assertEqual(report_data(self.day, self.day, self.pool)["total"], 1)

    def test_empty_data_and_ties(self):
        data = report_data(self.day, self.day)
        self.assertEqual(data["peak_hour"], "Sem registros")
        self.assertEqual(data["peak_shift"], "Sem registros")
        self.assertEqual(data["shifts"][0]["peak_hour"], "Sem registros")
        self.event(9)
        self.event(14)
        data = report_data(self.day, self.day)
        self.assertEqual(data["peak_shift"], "Manhã, Tarde")
        self.assertEqual(data["peak_hour"], "09h, 14h")

    def test_date_range_validation(self):
        for start, end in [(self.day, self.day - timedelta(days=1)), (self.day, self.day + timedelta(days=366))]:
            self.assertFalse(ReportFilterForm({"start": start, "end": end}).is_valid())

    def test_operator_cannot_access_dashboard_exports_or_activity_creation(self):
        self.client.force_login(self.operator)
        for url in [reverse("reports:dashboard"), reverse("reports:export", args=["excel"]),
                    reverse("reports:export", args=["pdf"]), reverse("activities:create")]:
            self.assertEqual(self.client.get(url).status_code, 403)

    def test_manager_dashboard_exports_and_excel_formula_protection(self):
        self.park.name = '=HYPERLINK("https://example.com")'
        self.park.save()
        self.event(10)
        self.client.force_login(self.manager)
        query = {"start": self.day.isoformat(), "end": self.day.isoformat(), "activity": self.park.pk}
        page = self.client.get(reverse("reports:dashboard"), query)
        self.assertContains(page, "O movimento em números.")
        response = self.client.get(reverse("reports:export", args=["excel"]), query)
        workbook = load_workbook(BytesIO(b"".join(response.streaming_content)))
        self.assertEqual(workbook["Atividades"]["A2"].value, self.park.name)
        self.assertEqual(workbook["Atividades"]["A2"].data_type, "s")
        self.assertEqual(workbook["Histórico"].max_row, 2)
        pdf = self.client.get(reverse("reports:export", args=["pdf"]), query)
        self.assertTrue(b"".join(pdf.streaming_content).startswith(b"%PDF-"))
        invalid = self.client.get(reverse("reports:export", args=["pdf"]), {"start": "inválido"})
        self.assertEqual(invalid.status_code, 400)

    def test_activity_crud_and_preserved_history(self):
        self.event(10)
        self.client.force_login(self.manager)
        response = self.client.post(reverse("activities:create"), {"name": "Quadra", "description": "Esportes", "active": "on"})
        self.assertEqual(response.status_code, 302)
        response = self.client.post(reverse("activities:edit", args=[self.park.pk]), {"name": "Parquinho", "description": "Pausado"})
        self.assertEqual(response.status_code, 302)
        self.park.refresh_from_db()
        self.assertFalse(self.park.active)
        self.assertEqual(report_data(self.day, self.day)["total"], 1)
        self.assertContains(self.client.get(reverse("activities:index")), "Quadra")

    def test_macro_report_keeps_all_activities_after_operator_assignment_changes(self):
        self.park.operators.add(self.operator)
        self.event(10)
        self.event(14, activity=self.pool)
        self.park.operators.clear()
        self.client.force_login(self.manager)
        data = report_data(self.day, self.day)
        self.assertEqual(data["total"], 2)
        self.assertEqual(len(data["activities"]), 2)
        query = {"start": self.day.isoformat(), "end": self.day.isoformat()}
        self.assertEqual(self.client.get(reverse("reports:dashboard"), query).status_code, 200)
        response = self.client.get(reverse("reports:export", args=["excel"]), query)
        workbook = load_workbook(BytesIO(b"".join(response.streaming_content)))
        self.assertEqual(workbook["Histórico"].max_row, 3)
