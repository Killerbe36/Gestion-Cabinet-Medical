from datetime import timedelta

from django.core.exceptions import ValidationError
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from AccountApp.models import Doctor, Patient
from AppointmentApp.admin import AppointmentAdminForm
from AppointmentApp.models import Appointment


class AppointmentValidationTests(TestCase):
    def setUp(self):
        self.doctor = Doctor.objects.create(
            username='doctor',
            license_number='123456',
        )
        self.patient = Patient.objects.create(
            username='patient',
            national_id='12345678',
            birth_date=timezone.localdate() - timedelta(days=1),
        )
        self.appointment_date = timezone.now() + timedelta(days=1)

    def create_appointment(self, appointment_date):
        return Appointment(
            reason='Consultation',
            appointment_date=appointment_date,
            doctor=self.doctor,
            patient=self.patient,
        )

    def test_creates_appointment_with_future_date(self):
        appointment = self.create_appointment(self.appointment_date)

        appointment.full_clean()
        appointment.save()

        self.assertIsNotNone(appointment.pk)

    def test_full_clean_rejects_new_appointment_with_past_date(self):
        appointment = self.create_appointment(timezone.now() - timedelta(days=1))

        with self.assertRaises(ValidationError):
            appointment.full_clean()

    def test_full_clean_rejects_changing_appointment_date_to_past(self):
        appointment = self.create_appointment(self.appointment_date)
        appointment.save()
        appointment.appointment_date = timezone.now() - timedelta(days=1)

        with self.assertRaises(ValidationError):
            appointment.full_clean()

    def test_status_only_update_allows_existing_past_appointment(self):
        appointment = self.create_appointment(self.appointment_date)
        appointment.save()
        Appointment.objects.filter(pk=appointment.pk).update(
            appointment_date=timezone.now() - timedelta(days=1)
        )
        appointment.refresh_from_db()
        appointment.status = Appointment.Status.CANCELLED
        appointment.save(update_fields=['status'])

        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.CANCELLED)

    def test_database_rejects_same_doctor_at_same_datetime(self):
        self.create_appointment(self.appointment_date).save()
        duplicate = self.create_appointment(self.appointment_date)

        with self.assertRaises(IntegrityError), transaction.atomic():
            duplicate.save()

    def test_different_doctors_can_have_same_datetime(self):
        self.create_appointment(self.appointment_date).save()
        another_doctor = Doctor.objects.create(
            username='another-doctor',
            license_number='654321',
        )
        appointment = self.create_appointment(self.appointment_date)
        appointment.doctor = another_doctor

        appointment.save()

        self.assertIsNotNone(appointment.pk)

    def test_status_choices_and_duration_validation(self):
        appointment = self.create_appointment(self.appointment_date)
        appointment.full_clean()
        self.assertEqual(appointment.status, Appointment.Status.PENDING)
        self.assertEqual(appointment.duration_minutes, 30)

        appointment.status = 'UNKNOWN'
        with self.assertRaises(ValidationError):
            appointment.full_clean()

        appointment.status = Appointment.Status.CONFIRMED
        appointment.duration_minutes = -1
        with self.assertRaises(ValidationError):
            appointment.full_clean()

        appointment.duration_minutes = 0
        appointment.full_clean()


class AppointmentAdminTests(TestCase):
    def setUp(self):
        self.doctor = Doctor.objects.create(
            username='admin-doctor',
            license_number='234567',
        )
        self.patient = Patient.objects.create(
            username='admin-patient',
            national_id='23456789',
            birth_date=timezone.localdate() - timedelta(days=1),
        )

    def form_data(self, appointment_date, **overrides):
        data = {
            'reason': 'Consultation',
            'prescription': '',
            'status': Appointment.Status.PENDING,
            'duration_minutes': '30',
            'appointment_date': timezone.localtime(appointment_date).strftime(
                '%Y-%m-%d %H:%M:%S'
            ),
            'doctor': str(self.doctor.pk),
            'patient': str(self.patient.pk),
        }
        data.update(overrides)
        return data

    def test_appointment_is_registered_with_its_validating_admin_form(self):
        self.assertIn(Appointment, admin.site._registry)
        self.assertIs(
            admin.site._registry[Appointment].form,
            AppointmentAdminForm,
        )

    def test_admin_form_rejects_new_appointment_with_past_date(self):
        form = AppointmentAdminForm(
            data=self.form_data(timezone.now() - timedelta(days=1))
        )

        self.assertFalse(form.is_valid())
        self.assertIn('appointment_date', form.errors)

    def test_admin_form_accepts_and_saves_future_appointment(self):
        future_date = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        form = AppointmentAdminForm(data=self.form_data(future_date))

        self.assertTrue(form.is_valid(), form.errors)
        appointment = form.save()
        self.assertIsNotNone(appointment.pk)

    def test_admin_form_rejects_duplicate_doctor_and_datetime(self):
        appointment_date = (timezone.now() + timedelta(days=1)).replace(
            microsecond=0
        )
        Appointment.objects.create(
            reason='Existing consultation',
            appointment_date=appointment_date,
            doctor=self.doctor,
            patient=self.patient,
        )
        form = AppointmentAdminForm(data=self.form_data(appointment_date))

        self.assertFalse(form.is_valid())
        self.assertIn('__all__', form.errors)

    def test_admin_form_rejects_changing_existing_date_to_past(self):
        appointment_date = (timezone.now() + timedelta(days=1)).replace(
            microsecond=0
        )
        appointment = Appointment.objects.create(
            reason='Consultation',
            appointment_date=appointment_date,
            doctor=self.doctor,
            patient=self.patient,
        )
        past_date = (timezone.now() - timedelta(days=1)).replace(microsecond=0)
        form = AppointmentAdminForm(
            data=self.form_data(past_date),
            instance=appointment,
        )

        self.assertFalse(form.is_valid())
        self.assertIn('appointment_date', form.errors)

    def test_admin_form_allows_status_only_edit_of_past_appointment(self):
        future_date = (timezone.now() + timedelta(days=1)).replace(microsecond=0)
        appointment = Appointment.objects.create(
            reason='Consultation',
            appointment_date=future_date,
            doctor=self.doctor,
            patient=self.patient,
        )
        past_date = (timezone.now() - timedelta(days=1)).replace(microsecond=0)
        Appointment.objects.filter(pk=appointment.pk).update(
            appointment_date=past_date
        )
        appointment.refresh_from_db()
        form = AppointmentAdminForm(
            data=self.form_data(
                past_date,
                status=Appointment.Status.CANCELLED,
            ),
            instance=appointment,
        )

        self.assertTrue(form.is_valid(), form.errors)
        appointment = form.save()
        self.assertEqual(appointment.status, Appointment.Status.CANCELLED)


class AppointmentAdminWorkflowTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.admin_user = user_model.objects.create_superuser(
            username='appointment-admin',
            email='appointment-admin@example.com',
            password='Appointment-admin-password-123!',
        )
        self.client.force_login(self.admin_user)
        self.doctor = Doctor.objects.create(
            username='workflow-doctor',
            license_number='345678',
        )
        self.patient = Patient.objects.create(
            username='workflow-patient',
            national_id='34567890',
            birth_date=timezone.localdate() - timedelta(days=1),
        )

    def admin_url(self, model, action, object_id=None):
        route = f'admin:{model._meta.app_label}_{model._meta.model_name}_{action}'
        if object_id is None:
            return reverse(route)
        return reverse(route, kwargs={'object_id': object_id})

    def form_data(self, appointment_date, **overrides):
        local_date = timezone.localtime(appointment_date)
        data = {
            'reason': 'Consultation',
            'prescription': '',
            'status': Appointment.Status.PENDING,
            'duration_minutes': '30',
            'appointment_date_0': local_date.strftime('%Y-%m-%d'),
            'appointment_date_1': local_date.strftime('%H:%M:%S'),
            'doctor': str(self.doctor.pk),
            'patient': str(self.patient.pk),
        }
        data.update(overrides)
        return data

    def test_create_list_and_open_appointment_in_admin(self):
        add_url = self.admin_url(Appointment, 'add')
        self.assertEqual(self.client.get(add_url).status_code, 200)

        appointment_date = (timezone.now() + timedelta(days=2)).replace(
            microsecond=0
        )
        response = self.client.post(
            add_url,
            self.form_data(appointment_date),
        )
        self.assertEqual(
            response.status_code,
            302,
            response.context['adminform'].form.errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        appointment = Appointment.objects.get(
            doctor=self.doctor,
            appointment_date=appointment_date,
        )
        self.assertEqual(appointment.patient, self.patient)

        list_response = self.client.get(
            self.admin_url(Appointment, 'changelist'),
            {'q': self.patient.username},
        )
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, self.patient.username)
        self.assertEqual(
            self.client.get(
                self.admin_url(Appointment, 'change', appointment.pk)
            ).status_code,
            200,
        )

    def test_admin_rejects_past_appointment_dates(self):
        response = self.client.post(
            self.admin_url(Appointment, 'add'),
            self.form_data(timezone.now() - timedelta(days=1)),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            'appointment_date',
            response.context['adminform'].form.errors,
        )
        self.assertFalse(Appointment.objects.exists())

    def test_edit_appointment_persists_changes(self):
        appointment_date = (timezone.now() + timedelta(days=2)).replace(
            microsecond=0
        )
        appointment = Appointment.objects.create(
            reason='Initial consultation',
            appointment_date=appointment_date,
            doctor=self.doctor,
            patient=self.patient,
        )
        changed_date = appointment_date + timedelta(days=1)
        response = self.client.post(
            self.admin_url(Appointment, 'change', appointment.pk),
            self.form_data(
                changed_date,
                reason='Follow-up',
                status=Appointment.Status.CONFIRMED,
                duration_minutes='45',
            ),
        )

        self.assertEqual(
            response.status_code,
            302,
            response.context['adminform'].form.errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        appointment.refresh_from_db()
        self.assertEqual(appointment.appointment_date, changed_date)
        self.assertEqual(appointment.reason, 'Follow-up')
        self.assertEqual(appointment.status, Appointment.Status.CONFIRMED)
        self.assertEqual(appointment.duration_minutes, 45)

    def test_delete_appointment_through_admin(self):
        appointment = Appointment.objects.create(
            reason='Delete consultation',
            appointment_date=timezone.now() + timedelta(days=2),
            doctor=self.doctor,
            patient=self.patient,
        )
        delete_url = self.admin_url(Appointment, 'delete', appointment.pk)

        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url, {'post': 'yes'})

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Appointment.objects.filter(pk=appointment.pk).exists())

    def test_deleting_related_accounts_through_admin_cascades_appointments(self):
        appointment = Appointment.objects.create(
            reason='Cascading consultation',
            appointment_date=timezone.now() + timedelta(days=2),
            doctor=self.doctor,
            patient=self.patient,
        )
        response = self.client.post(
            self.admin_url(Doctor, 'delete', self.doctor.pk),
            {'post': 'yes'},
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Doctor.objects.filter(pk=self.doctor.pk).exists())
        self.assertFalse(Appointment.objects.filter(pk=appointment.pk).exists())

        another_doctor = Doctor.objects.create(
            username='second-workflow-doctor',
            license_number='456789',
        )
        another_appointment = Appointment.objects.create(
            reason='Patient cascade consultation',
            appointment_date=timezone.now() + timedelta(days=3),
            doctor=another_doctor,
            patient=self.patient,
        )
        response = self.client.post(
            self.admin_url(Patient, 'delete', self.patient.pk),
            {'post': 'yes'},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Patient.objects.filter(pk=self.patient.pk).exists())
        self.assertFalse(Appointment.objects.filter(pk=another_appointment.pk).exists())

    def test_staff_without_appointment_permissions_is_restricted(self):
        staff_user = get_user_model().objects.create_user(
            username='appointment-staff',
            password='Appointment-staff-password-123!',
            is_staff=True,
        )
        self.client.force_login(staff_user)

        self.assertEqual(
            self.client.get(self.admin_url(Appointment, 'changelist')).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(self.admin_url(Appointment, 'add')).status_code,
            403,
        )
