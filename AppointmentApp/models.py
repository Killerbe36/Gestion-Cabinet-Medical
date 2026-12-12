
from django.db import models
from django.core.validators import FileExtensionValidator
from django.core.exceptions import ValidationError
from django.utils import timezone


class Appointment(models.Model):

    # Appointment status
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'En attente'
        CONFIRMED = 'CONFIRMED', 'Confirmé'
        CANCELLED = 'CANCELLED', 'Annulé'

    # Appointment information
    reason = models.TextField()

    prescription = models.FileField(
        upload_to='prescriptions/',
        blank=True,
        null=True,
        validators=[
            FileExtensionValidator(
                allowed_extensions=['pdf']
            )
        ]
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING
    )

    duration_minutes = models.PositiveIntegerField(
        default=30
    )

    appointment_date = models.DateTimeField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    # Relationships
    doctor = models.ForeignKey(
        'AccountApp.Doctor',
        on_delete=models.CASCADE,
        related_name='appointments'
    )

    patient = models.ForeignKey(
        'AccountApp.Patient',
        on_delete=models.CASCADE,
        related_name='appointments'
    )

    # Validate appointment date
    def clean(self):
        super().clean()

        if self.appointment_date is None:
            return

        date_changed = True

        # Check whether this appointment already exists
        if self.pk:
            previous_date = (
                type(self).objects
                .filter(pk=self.pk)
                .values_list('appointment_date', flat=True)
                .first()
            )

            if previous_date is not None:
                date_changed = (
                    previous_date != self.appointment_date
                )

        # New appointments or modified dates must be in the future
        if date_changed and self.appointment_date <= timezone.now():
            raise ValidationError({
                'appointment_date':
                    "Appointment date must be in the future."
            })

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=['doctor', 'appointment_date'],
                name='unique_doctor_appointment_datetime'
            )
        ]

        ordering = ['appointment_date']
