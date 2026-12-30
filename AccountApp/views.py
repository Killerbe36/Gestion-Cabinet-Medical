from django.contrib.auth import authenticate, login
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .forms import InscriptionPatientForm


def home(request):
    return render(request, 'AccountApp/home.html')


@require_http_methods(['GET', 'POST'])
def inscription(request):
    if request.user.is_authenticated:
        return redirect('home')

    form = InscriptionPatientForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        patient = form.save()
        authenticated_patient = authenticate(
            request,
            username=patient.username,
            password=form.cleaned_data['password1'],
        )
        if authenticated_patient is not None:
            login(request, authenticated_patient)
        return redirect('home')

    return render(request, 'AccountApp/register.html', {'form': form})
