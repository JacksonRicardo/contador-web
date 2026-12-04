from django.contrib.auth.decorators import login_required, permission_required
from urllib.parse import urlencode
from django.http import HttpResponseBadRequest
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .exports import excel_response, pdf_response
from .forms import filter_form
from .services import report_data


@login_required
@permission_required("reports.view_dashboard", raise_exception=True)
@never_cache
@require_GET
def dashboard(request):
    form = filter_form(request.GET)
    data = report_data(**form.cleaned_data) if form.is_valid() else None
    return render(request, "reports/dashboard.html", {
        "form": form, "report": data, "query": urlencode(form.data),
    })


@login_required
@permission_required("reports.export_reports", raise_exception=True)
@never_cache
@require_GET
def export(request, kind):
    form = filter_form(request.GET)
    if not form.is_valid():
        return HttpResponseBadRequest("Filtros inválidos. Volte ao dashboard e confira as datas e a atividade.", content_type="text/plain; charset=utf-8")
    data = report_data(**form.cleaned_data)
    if kind == "excel":
        return excel_response(data)
    if kind == "pdf":
        return pdf_response(data)
    return HttpResponseBadRequest("Formato inválido.")
