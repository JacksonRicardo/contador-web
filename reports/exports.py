from datetime import date, datetime
from io import BytesIO
from xml.sax.saxutils import escape

from django.http import FileResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def file_response(buffer, extension, content_type, start, end):
    buffer.seek(0)
    period = f"{start}" if start == end else f"{start}-a-{end}"
    return FileResponse(buffer, as_attachment=True, filename=f"contafluxo-{period}.{extension}", content_type=content_type)


def daily_activity_rows(data):
    daily_totals = {(item["date"], item["activity_id"]): item["total"] for item in data["daily_activities"]}
    activities = sorted(data["activities"], key=lambda item: item["activity__name"])
    return [[day["date"], activity["activity__name"], daily_totals.get((day["date"], activity["activity_id"]), 0)]
            for day in data["days"] for activity in activities]


def excel_response(data):
    book = Workbook()
    summary = book.active
    summary.title = "Resumo"
    for row in [
        ["ContaFluxo", "Relatório de contagens"], ["De", data["start"]], ["Até", data["end"]],
        ["Atividade", str(data["selected_activity"] or "Todas")], ["Fuso", timezone.get_current_timezone_name()],
        ["Gerado em", data["generated_at"].replace(tzinfo=None)],
        ["Total válido", data["total"]], ["Correções", data["corrections"]],
        ["Turno de maior movimento", data["peak_shift"]], ["Faixa horária de pico (acumulada)", data["peak_hour"]],
    ]:
        summary.append(row)
    sheets = {
        "Por dia": [["Data", "Manhã", "Tarde", "Noite", "Total"]]
        + [[day["date"], day["morning"], day["afternoon"], day["night"], day["total"]] for day in data["days"]],
        "Por dia e atividade": [["Data", "Atividade", "Total"]]
        + [[item["date"], item["activity__name"], item["total"]] for item in data["daily_activities"]],
        "Turnos": [["Turno", "Horário", "Total", "Hora de pico", "Contagens no pico"]]
        + [[s["name"], s["range"], s["total"], s["peak_hour"], s["peak_total"]] for s in data["shifts"]],
        "Por hora": [["Hora local", "Total"]] + [[h["label"], h["total"]] for h in data["hours"]],
        "Atividades": [["Data", "Atividade", "Total"]] + daily_activity_rows(data),
    }
    for name, rows in sheets.items():
        sheet = book.create_sheet(name)
        for row in rows:
            sheet.append(row)
    audit = book.create_sheet("Histórico")
    audit.append(["ID", "Atividade", "Operador", "Data e hora local", "Variação", "Corrige ID", "Situação"])
    # IDs corrigidos são resolvidos em uma consulta, evitando uma consulta por linha.
    corrected = set(data["audit"].exclude(correction_of=None).values_list("correction_of_id", flat=True))
    for event in data["audit"].order_by("created_at", "pk").iterator(chunk_size=1000):
        audit.append([event.pk, event.activity.name, event.user.get_username(), timezone.localtime(event.created_at).replace(tzinfo=None),
                      event.delta, event.correction_of_id, "Correção" if event.delta == -1 else ("Desfeito" if event.pk in corrected else "Válido")])
    for sheet in book:
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for row in sheet:
            for cell in row:
                if isinstance(cell.value, str):
                    cell.data_type = "s"  # Texto do usuário nunca é fórmula de Excel.
                elif isinstance(cell.value, datetime):
                    cell.number_format = "dd/mm/yyyy hh:mm:ss"
                elif isinstance(cell.value, date):
                    cell.number_format = "dd/mm/yyyy"
        for cell in sheet[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = PatternFill("solid", fgColor="143F3C")
        for column in sheet.columns:
            sheet.column_dimensions[column[0].column_letter].width = min(48, max(16, max(len(str(c.value or "")) for c in column) + 2))
    buffer = BytesIO()
    book.save(buffer)
    return file_response(buffer, "xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", data["start"], data["end"])


def pdf_response(data):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title="ContaFluxo — Relatório", rightMargin=36, leftMargin=36)
    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    elements = [Paragraph("ContaFluxo · Relatório de contagens", styles["Title"])]
    for line in [
        f"Período: {data['start']:%d/%m/%Y} a {data['end']:%d/%m/%Y}",
        f"Gerado em: {data['generated_at']:%d/%m/%Y às %H:%M:%S}",
        f"Atividade: {data['selected_activity'] or 'Todas'}", f"Fuso: {timezone.get_current_timezone_name()}",
        f"Contagens válidas: {data['total']} · Correções: {data['corrections']}",
        f"Turno de maior movimento: {data['peak_shift']}",
        f"Pico por faixa horária (acumulado no período): {data['peak_hour']} · {data['peak_total']} contagens",
    ]:
        elements.append(Paragraph(escape(line), body))
    sections = [
        ("Por dia", [["Data", "Manhã", "Tarde", "Noite", "Total"]]
         + [[f"{day['date']:%d/%m/%Y}", str(day["morning"]), str(day["afternoon"]), str(day["night"]), str(day["total"])]
            for day in data["days"]]),
        ("Por dia e atividade", [["Data", "Atividade", "Total"]]
         + ([[f"{day:%d/%m/%Y}", name, str(total)] for day, name, total in daily_activity_rows(data)]
            or [["—", "Nenhuma atividade no período.", "0"]])),
        ("Por turno", [["Turno", "Horário", "Total", "Hora de pico", "Contagens no pico"]]
         + [[s["name"], s["range"], str(s["total"]), s["peak_hour"], str(s["peak_total"])] for s in data["shifts"]]),
        ("Por hora", [["Hora local", "Total"]] + [[h["label"], str(h["total"])] for h in data["hours"]]),
    ]
    for title, rows in sections:
        elements.extend([Spacer(1, 16), Paragraph(title, styles["Heading2"])])
        table = Table([[Paragraph(escape(str(c)), body) for c in row] for row in rows], repeatRows=1, hAlign="LEFT", colWidths=[doc.width / len(rows[0])] * len(rows[0]))
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dceee9")),
                                  ("LINEBELOW", (0, 0), (-1, -1), .4, colors.HexColor("#d9e1df")),
                                  ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
        elements.append(table)
    elements.extend([Spacer(1, 16), Paragraph("Correções retiram a contagem do horário original. Noite inclui 00h às 05h59. O Excel inclui o histórico completo das operações do período.", body)])
    doc.build(elements)
    return file_response(buffer, "pdf", "application/pdf", data["start"], data["end"])
