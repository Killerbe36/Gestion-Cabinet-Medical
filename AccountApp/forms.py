from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Patient


class InscriptionPatientForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Patient
        fields = (
            'username',
            'national_id',
            'first_name',
            'last_name',
            'email',
            'phone',
            'birth_date',
        )
        labels = {
            'national_id': 'CIN / National ID',
            'phone': 'Phone number',
            'birth_date': 'Date of birth',
        }
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ('first_name', 'last_name', 'email', 'phone'):
            self.fields[field_name].required = True
