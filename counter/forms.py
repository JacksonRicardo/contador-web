from django import forms


class CountForm(forms.Form):
    delta = forms.TypedChoiceField(choices=[(1, "Somar"), (-1, "Corrigir")], coerce=int)
    operation_id = forms.UUIDField()
