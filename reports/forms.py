from datetime import timedelta

from django import forms
from django.utils import timezone
from activities.models import Activity


class ReportFilterForm(forms.Form):
    start = forms.DateField(label="De", widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    end = forms.DateField(label="Até", widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    activity = forms.ModelChoiceField(label="Atividade", queryset=Activity.objects.all(), required=False, empty_label="Todas as atividades", widget=forms.Select(attrs={"class": "form-select"}))

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and end:
            if end < start:
                raise forms.ValidationError("A data final deve ser igual ou posterior à inicial.")
            if end - start > timedelta(days=365):
                raise forms.ValidationError("Selecione no máximo 366 dias por relatório.")
        return data


def filter_form(params):
    data = params.copy()
    if not data:
        data = {"start": timezone.localdate().isoformat(), "end": timezone.localdate().isoformat()}
    return ReportFilterForm(data)
