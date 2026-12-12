
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinLengthValidator, RegexValidator
from django.core.exceptions import ValidationError
from django.utils import timezone


# Phone number validation: exactly 8 digits
phone_number_validator = RegexValidator(
    regex=r'^\d{8}$',
    message="Phone number must contain exactly 8 digits"
)


# Birth date must be in the past
def validate_birth_date(value):
    if value >= timezone.localdate():
        raise ValidationError("Birth date must be in the past.")


# Kept because the existing initial migration imports this function.
# It is no longer attached to the Specialty model.
def specialty_name_validator(value):
    if value != value.capitalize():
        raise ValidationError(
            "Specialty name must start with a capital letter."
        )


# 1. Custom User
class User(AbstractUser):
    pass


# 2. Doctor
class Doctor(User):

    license_number = models.CharField(
        max_length=6,
        unique=True,
        validators=[MinLengthValidator(6)]
    )

    phone_number = models.CharField(
        max_length=8,
        blank=True,
        null=True,
        validators=[phone_number_validator]
    )

    specialties = models.ManyToManyField(
        'Specialty',
        related_name='doctors'
    )

    class Meta:
        verbose_name = 'doctor'
        verbose_name_plural = 'doctors'
# 3. Patient
class Patient(User):
    class Meta:
        verbose_name = 'patient'
        verbose_name_plural = 'patients'

    national_id = models.CharField(
        max_length=8,
        unique=True,
        validators=[
            MinLengthValidator(8),
            RegexValidator(
                regex=r'^\d{8}$',
                message="National ID must contain exactly 8 digits"
            )
        ]
    )

    phone = models.CharField(
        max_length=8,
        blank=True,
        null=True,
        validators=[phone_number_validator]
    )

    birth_date = models.DateField(
        validators=[validate_birth_date]
    )


# 4. Specialty
class Specialty(models.Model):
    verbose_name_plural = 'specialties'
    
    name = models.CharField(
        max_length=100,
        unique=True
    )

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']
