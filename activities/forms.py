from django import forms
from .access import eligible_operators
from .models import Activity


class ActivityForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["operators"].queryset = eligible_operators()

    class Meta:
        model = Activity
        fields = ["name", "description", "active", "operators"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "autofocus": True}),
            "description": forms.TextInput(attrs={"class": "form-control"}),
            "active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "operators": forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
        }
