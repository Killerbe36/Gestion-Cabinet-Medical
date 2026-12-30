from django.urls import path

from .views import inscription

urlpatterns = [
    path('register/', inscription, name='register'),
]
