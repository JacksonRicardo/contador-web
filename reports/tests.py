import uuid
from datetime import datetime, timedelta
from io import BytesIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from reportlab.platypus import Table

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

    def event(self, hour, activity=None, delta=1, original=None, day=None):
        day = day or self.day
        timestamp = datetime.combine(day, datetime.min.time(), tzinfo=ZoneInfo("America/Sao_Paulo")).replace(hour=hour)
        return CountEvent.objects.create(activity=activity or self.park, user=self.operator, date=day,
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
        self.assertEqual(workbook["Atividades"]["B2"].value, self.park.name)
        self.assertEqual(workbook["Atividades"]["B2"].data_type, "s")
        self.assertEqual(workbook["Por dia e atividade"]["B2"].value, self.park.name)
        self.assertEqual(workbook["Por dia e atividade"]["B2"].data_type, "s")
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

    def test_daily_totals_keep_local_dates_corrections_and_empty_days(self):
        first = self.day - timedelta(days=2)
        second = self.day - timedelta(days=1)
        self.event(9, day=first)
        self.event(23, day=first)  # No UTC este registro já está no dia seguinte.
        self.event(0, day=second)
        self.event(13, self.pool, day=second)
        original = self.event(9, day=second)
        self.event(15, delta=-1, original=original, day=second)
        self.event(22, day=first - timedelta(days=1))
        self.event(1, day=self.day + timedelta(days=1))

        data = report_data(first, self.day)
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["days"], [
            {"date": first, "morning": 1, "afternoon": 0, "night": 1, "total": 2},
            {"date": second, "morning": 0, "afternoon": 1, "night": 1, "total": 2},
            {"date": self.day, "morning": 0, "afternoon": 0, "night": 0, "total": 0},
        ])
        self.assertEqual([(item["date"], item["activity__name"], item["total"])
                          for item in data["daily_activities"]], [
            (first, "Parquinho", 2), (second, "Parquinho", 1), (second, "Piscina", 1),
        ])
        self.assertEqual(sum(day["total"] for day in data["days"]), data["total"])
        self.assertEqual(sum(item["total"] for item in data["daily_activities"]), data["total"])
        filtered = report_data(first, self.day, self.pool)
        self.assertEqual([day["total"] for day in filtered["days"]], [0, 1, 0])
        self.assertEqual([item["activity_id"] for item in filtered["daily_activities"]], [self.pool.pk])

    def test_dates_are_visible_on_dashboard_and_in_both_exports(self):
        first = self.day - timedelta(days=2)
        middle = self.day - timedelta(days=1)
        self.event(23, day=middle)
        self.event(14, self.pool, day=self.day)
        self.client.force_login(self.manager)
        query = {"start": first.isoformat(), "end": self.day.isoformat()}
        page = self.client.get(reverse("reports:dashboard"), query)
        self.assertContains(page, "Participações por data")
        self.assertContains(page, "Gerado em")
        self.assertContains(page, f"{middle:%d/%m/%Y}")
        generated = page.context["report"]["generated_at"]

        response = self.client.get(reverse("reports:export", args=["excel"]), query)
        self.assertIn(f"{first}-a-{self.day}.xlsx", response["Content-Disposition"])
        workbook = load_workbook(BytesIO(b"".join(response.streaming_content)))
        daily = list(workbook["Por dia"].values)
        self.assertEqual([row[0].date() for row in daily[1:]], [first, middle, self.day])
        self.assertEqual([row[-1] for row in daily[1:]], [0, 1, 1])
        self.assertEqual(workbook["Por dia"]["A2"].number_format, "dd/mm/yyyy")
        self.assertEqual(list(workbook["Por dia e atividade"].values)[1][0].date(), middle)
        self.assertEqual(workbook["Resumo"]["B2"].number_format, "dd/mm/yyyy")
        self.assertEqual(workbook["Resumo"]["B6"].number_format, "dd/mm/yyyy hh:mm:ss")
        self.assertEqual(workbook["Histórico"]["D2"].number_format, "dd/mm/yyyy hh:mm:ss")

        # Lê o conteúdo real do PDF sem compressão, incluindo uma data que não é
        # início, fim ou geração do relatório: ela precisa aparecer nas tabelas.
        with patch("reportlab.rl_config.pageCompression", 0):
            response = self.client.get(reverse("reports:export", args=["pdf"]), query)
            pdf = b"".join(response.streaming_content)
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertIn(f"{first}-a-{self.day}.pdf", response["Content-Disposition"])
        self.assertGreaterEqual(pdf.count(f"{middle:%d/%m/%Y}".encode()), 2)
        self.assertIn(b"Gerado em:", pdf)
        self.assertIn(f"{generated:%d/%m/%Y}".encode(), pdf)

    def test_single_empty_day_exports_with_date_and_zero(self):
        data = report_data(self.day, self.day)
        self.assertEqual(data["days"], [
            {"date": self.day, "morning": 0, "afternoon": 0, "night": 0, "total": 0},
        ])
        self.assertEqual(data["daily_activities"], [])
        self.client.force_login(self.manager)
        query = {"start": self.day.isoformat(), "end": self.day.isoformat()}
        for kind, extension in [("excel", "xlsx"), ("pdf", "pdf")]:
            response = self.client.get(reverse("reports:export", args=[kind]), query)
            self.assertEqual(response.status_code, 200)
            self.assertIn(f"contafluxo-{self.day}.{extension}", response["Content-Disposition"])
            content = b"".join(response.streaming_content)
            if kind == "excel":
                workbook = load_workbook(BytesIO(content))
                self.assertEqual(workbook["Por dia"]["A2"].value.date(), self.day)
                self.assertEqual(workbook["Por dia"]["E2"].value, 0)
                self.assertEqual(list(workbook["Atividades"].values), [
                    ("Data", "Atividade", "Total"),
                    (datetime.combine(self.day, datetime.min.time()), "Parquinho", 0),
                    (datetime.combine(self.day, datetime.min.time()), "Piscina", 0),
                ])
            else:
                self.assertTrue(content.startswith(b"%PDF-"))

    def test_exports_list_daily_activity_totals_including_zeros_and_respect_filter(self):
        first = self.day - timedelta(days=2)
        middle = self.day - timedelta(days=1)
        self.event(23, day=first)  # A data local deve ser preservada.
        self.event(9, day=first)
        self.event(0, self.pool, day=middle)
        original = self.event(9, day=middle)
        self.event(15, delta=-1, original=original, day=middle)
        self.event(10, day=first - timedelta(days=1))
        self.event(10, self.pool, day=self.day + timedelta(days=1))
        self.client.force_login(self.manager)
        expected = [
            (first, "Parquinho", 2), (first, "Piscina", 0),
            (middle, "Parquinho", 0), (middle, "Piscina", 1),
            (self.day, "Parquinho", 0), (self.day, "Piscina", 0),
        ]
        for activity in (None, self.pool):
            with self.subTest(activity=activity):
                query = {"start": first.isoformat(), "end": self.day.isoformat()}
                if activity:
                    query["activity"] = activity.pk
                response = self.client.get(reverse("reports:export", args=["excel"]), query)
                workbook = load_workbook(BytesIO(b"".join(response.streaming_content)))
                sheet = workbook["Atividades"]
                rows = list(sheet.values)
                self.assertEqual(rows[0], ("Data", "Atividade", "Total"))
                self.assertEqual([(day.date(), name, total) for day, name, total in rows[1:]],
                                 [row for row in expected if not activity or row[1] == activity.name])
                self.assertEqual(sheet["A2"].number_format, "dd/mm/yyyy")
                self.assertEqual(sheet.auto_filter.ref, sheet.dimensions)
                self.assertEqual(sum(row[2] for row in rows[1:]), workbook["Resumo"]["B7"].value)

                # Inspeciona as células entregues ao ReportLab e gera o PDF real.
                with patch("reports.exports.Table", wraps=Table) as tables:
                    response = self.client.get(reverse("reports:export", args=["pdf"]), query)
                    self.assertEqual(response.status_code, 200)
                    self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF-"))
                pdf_tables = [[[cell.getPlainText() for cell in row] for row in call.args[0]]
                              for call in tables.call_args_list]
                activity_tables = [rows for rows in pdf_tables if rows[0] == ["Data", "Atividade", "Total"]]
                self.assertEqual(activity_tables, [[
                    ["Data", "Atividade", "Total"],
                    *[[f"{day:%d/%m/%Y}", name, str(total)] for day, name, total in expected
                      if not activity or name == activity.name],
                ]])
