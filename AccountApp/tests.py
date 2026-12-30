from datetime import timedelta

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.core.exceptions import ValidationError
from django.contrib.auth.models import Permission
from django.urls import reverse
from django.test import Client, RequestFactory
from django.test import TestCase
from django.utils import timezone

from AccountApp.models import Doctor, Patient, Specialty, User


class DoctorValidationTests(TestCase):
    def make_doctor(self, **overrides):
        values = {
            'username': 'doctor',
            'password': 'test-password',
            'license_number': '123456',
        }
        values.update(overrides)
        return Doctor(**values)

    def test_license_number_must_be_exactly_six_characters(self):
        self.make_doctor().full_clean()

        with self.assertRaises(ValidationError):
            self.make_doctor(license_number='12345').full_clean()

    def test_license_number_must_be_unique(self):
        self.make_doctor().save()

        with self.assertRaises(ValidationError):
            self.make_doctor(username='another-doctor').full_clean()

    def test_optional_phone_number_accepts_blank_and_none(self):
        for phone_number in ('', None):
            with self.subTest(phone_number=phone_number):
                self.make_doctor(phone_number=phone_number).full_clean()

    def test_phone_number_must_contain_eight_digits_when_provided(self):
        self.make_doctor(phone_number='12345678').full_clean()

        with self.assertRaises(ValidationError):
            self.make_doctor(phone_number='1234abcd').full_clean()


class PatientValidationTests(TestCase):
    def make_patient(self, **overrides):
        values = {
            'username': 'patient',
            'password': 'test-password',
            'national_id': '12345678',
            'birth_date': timezone.localdate() - timedelta(days=1),
        }
        values.update(overrides)
        return Patient(**values)

    def test_national_id_must_be_eight_digits(self):
        self.make_patient().full_clean()

        for national_id in ('1234567', '1234567a'):
            with self.subTest(national_id=national_id):
                with self.assertRaises(ValidationError):
                    self.make_patient(national_id=national_id).full_clean()

    def test_national_id_must_be_unique(self):
        self.make_patient().save()

        with self.assertRaises(ValidationError):
            self.make_patient(username='another-patient').full_clean()

    def test_optional_phone_accepts_blank_and_none(self):
        for phone in ('', None):
            with self.subTest(phone=phone):
                self.make_patient(phone=phone).full_clean()

    def test_phone_must_contain_eight_digits_when_provided(self):
        self.make_patient(phone='12345678').full_clean()

        with self.assertRaises(ValidationError):
            self.make_patient(phone='1234abcd').full_clean()

    def test_birth_date_must_be_in_the_past(self):
        self.make_patient().full_clean()

        with self.assertRaises(ValidationError):
            self.make_patient(birth_date=timezone.localdate()).full_clean()


class SpecialtyTests(TestCase):
    def test_name_must_be_unique(self):
        Specialty.objects.create(name='Cardiology')
        duplicate = Specialty(name='Cardiology')

        with self.assertRaises(ValidationError):
            duplicate.full_clean()

    def test_doctor_specialty_many_to_many_relationship(self):
        doctor = Doctor.objects.create(
            username='doctor',
            license_number='123456',
        )
        specialty = Specialty.objects.create(name='Cardiology')

        doctor.specialties.add(specialty)

        self.assertIn(doctor, specialty.doctors.all())


class AccountAdminTests(TestCase):
    def test_required_models_are_registered_with_admin(self):
        for model in (User, Doctor, Patient, Specialty):
            with self.subTest(model=model):
                self.assertIn(model, admin.site._registry)

    def test_doctor_and_patient_admins_respect_multi_table_inheritance(self):
        doctor_admin = admin.site._registry[Doctor]
        patient_admin = admin.site._registry[Patient]
        request = RequestFactory().get('/admin/')
        request.user = AnonymousUser()

        self.assertIsInstance(doctor_admin, UserAdmin)
        self.assertIsInstance(patient_admin, UserAdmin)
        self.assertIn(User, Doctor._meta.parents)
        self.assertIn(User, Patient._meta.parents)
        self.assertIn(
            'specialties',
            [field for _, options in doctor_admin.get_fieldsets(request)
             for field in options['fields']],
        )
        self.assertIn(
            'national_id',
            [field for _, options in patient_admin.get_fieldsets(request)
             for field in options['fields']],
        )
        self.assertNotIn('password', doctor_admin.list_display)
        self.assertNotIn('password', patient_admin.list_display)
        for model_admin in (doctor_admin, patient_admin):
            field_names = [
                field for _, options in model_admin.get_fieldsets(request)
                for field in options['fields']
            ]
            self.assertNotIn('password', field_names)

    def test_user_admin_uses_django_password_management(self):
        user_admin = admin.site._registry[User]
        request = RequestFactory().get('/admin/')
        request.user = AnonymousUser()
        add_form = user_admin.get_form(request)

        self.assertIn('password1', add_form.base_fields)
        self.assertIn('password2', add_form.base_fields)
        self.assertNotIn('password', user_admin.list_display)
        request.user = AnonymousUser()
        field_names = [field for _, options in user_admin.get_fieldsets(request)
                       for field in options['fields']]
        self.assertNotIn('password', field_names)

    def test_doctor_and_patient_add_forms_include_subclass_fields(self):
        request = RequestFactory().get('/admin/')
        request.user = AnonymousUser()

        doctor_form = admin.site._registry[Doctor].get_form(request)
        patient_form = admin.site._registry[Patient].get_form(request)

        self.assertTrue({
            'license_number',
            'phone_number',
            'specialties',
            'password1',
            'password2',
        }.issubset(doctor_form.base_fields))
        self.assertTrue({
            'national_id',
            'phone',
            'birth_date',
            'password1',
            'password2',
        }.issubset(patient_form.base_fields))


class AccountAdminWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            username='root-admin',
            email='root@example.com',
            password='Admin-password-123!',
        )

    def setUp(self):
        self.client.force_login(self.admin_user)

    def admin_url(self, model, action, object_id=None):
        route = f'admin:{model._meta.app_label}_{model._meta.model_name}_{action}'
        if object_id is None:
            return reverse(route)
        return reverse(route, kwargs={'object_id': object_id})

    def account_payload(self, username, password, **extra):
        return {
            'username': username,
            'password1': password,
            'password2': password,
            'usable_password': 'true',
            'first_name': 'Test',
            'last_name': 'Account',
            'email': f'{username}@example.com',
            **extra,
        }

    def test_create_doctor_and_assign_multiple_specialties(self):
        first = Specialty.objects.create(name='Cardiology')
        second = Specialty.objects.create(name='Neurology')
        response = self.client.post(
            self.admin_url(Doctor, 'add'),
            self.account_payload(
                'created-doctor',
                'Doctor-password-123!',
                license_number='456789',
                phone_number='12345678',
                specialties=[str(first.pk), str(second.pk)],
            ),
        )

        self.assertEqual(
            response.status_code,
            302,
            getattr(response.context.get('adminform'), 'form', None).errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        doctor = Doctor.objects.get(username='created-doctor')
        self.assertEqual(doctor.license_number, '456789')
        self.assertEqual(
            set(doctor.specialties.values_list('pk', flat=True)),
            {first.pk, second.pk},
        )
        self.assertNotEqual(doctor.password, 'Doctor-password-123!')
        self.assertTrue(doctor.check_password('Doctor-password-123!'))

    def test_create_patient_persists_user_and_patient_fields(self):
        birth_date = timezone.localdate() - timedelta(days=365 * 20)
        response = self.client.post(
            self.admin_url(Patient, 'add'),
            self.account_payload(
                'created-patient',
                'Patient-password-123!',
                national_id='87654321',
                phone='12345678',
                birth_date=birth_date.isoformat(),
            ),
        )

        self.assertEqual(
            response.status_code,
            302,
            getattr(response.context.get('adminform'), 'form', None).errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        patient = Patient.objects.get(username='created-patient')
        self.assertEqual(patient.national_id, '87654321')
        self.assertEqual(patient.phone, '12345678')
        self.assertEqual(patient.birth_date, birth_date)
        self.assertNotEqual(patient.password, 'Patient-password-123!')
        self.assertTrue(patient.check_password('Patient-password-123!'))

    def test_create_user_through_admin(self):
        response = self.client.post(
            self.admin_url(User, 'add'),
            self.account_payload('created-user', 'User-password-123!'),
        )

        self.assertEqual(
            response.status_code,
            302,
            response.context['adminform'].form.errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        user = User.objects.get(username='created-user')
        self.assertTrue(user.check_password('User-password-123!'))

    def test_edit_existing_user_persists_changes(self):
        user = User.objects.create_user(
            username='edit-user',
            password='Original-password-123!',
        )
        response = self.client.post(
            self.admin_url(User, 'change', user.pk),
            {
                'username': user.username,
                'first_name': 'Updated',
                'last_name': 'User',
                'email': 'updated-user@example.com',
                'is_active': 'on',
                'date_joined_0': user.date_joined.date().isoformat(),
                'date_joined_1': user.date_joined.strftime('%H:%M:%S'),
            },
        )

        self.assertEqual(
            response.status_code,
            302,
            response.context['adminform'].form.errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        user.refresh_from_db()
        self.assertEqual(user.first_name, 'Updated')
        self.assertEqual(user.last_name, 'User')
        self.assertTrue(user.check_password('Original-password-123!'))

    def test_admin_opens_creation_forms_for_each_account_model(self):
        for model in (User, Doctor, Patient, Specialty):
            with self.subTest(model=model):
                response = self.client.get(self.admin_url(model, 'add'))
                self.assertEqual(response.status_code, 200)

    def test_admin_lists_and_opens_each_account_model(self):
        user = User.objects.create_user(
            username='read-user',
            password='Read-password-123!',
        )
        doctor = Doctor.objects.create(
            username='read-doctor',
            license_number='777777',
        )
        patient = Patient.objects.create(
            username='read-patient',
            national_id='77777777',
            birth_date=timezone.localdate() - timedelta(days=1),
        )
        specialty = Specialty.objects.create(name='Read specialty')

        for model, record in (
            (User, user),
            (Doctor, doctor),
            (Patient, patient),
            (Specialty, specialty),
        ):
            with self.subTest(model=model):
                list_response = self.client.get(self.admin_url(model, 'changelist'))
                self.assertEqual(list_response.status_code, 200)
                self.assertContains(list_response, str(record))

                search_response = self.client.get(
                    self.admin_url(model, 'changelist'),
                    {'q': str(record)},
                )
                self.assertEqual(search_response.status_code, 200)
                self.assertContains(search_response, str(record))

                detail_response = self.client.get(
                    self.admin_url(model, 'change', record.pk)
                )
                self.assertEqual(detail_response.status_code, 200)

    def test_delete_user_doctor_patient_and_specialty_through_admin(self):
        user = User.objects.create_user(
            username='delete-user',
            password='Delete-password-123!',
        )
        doctor = Doctor.objects.create(
            username='delete-doctor',
            license_number='888888',
        )
        patient = Patient.objects.create(
            username='delete-patient',
            national_id='88888888',
            birth_date=timezone.localdate() - timedelta(days=1),
        )
        specialty = Specialty.objects.create(name='Delete specialty')
        retained_specialty = Specialty.objects.create(name='Retained specialty')
        doctor.specialties.add(specialty, retained_specialty)
        retained_doctor = Doctor.objects.create(
            username='retained-doctor',
            license_number='999999',
        )
        retained_doctor.specialties.add(specialty, retained_specialty)

        for model, record in (
            (User, user),
            (Doctor, doctor),
            (Patient, patient),
            (Specialty, specialty),
        ):
            with self.subTest(model=model):
                delete_url = self.admin_url(model, 'delete', record.pk)
                confirmation = self.client.get(delete_url)
                self.assertEqual(confirmation.status_code, 200)
                self.assertContains(confirmation, 'Are you sure')
                response = self.client.post(delete_url, {'post': 'yes'})
                self.assertEqual(response.status_code, 302)
                self.assertFalse(model.objects.filter(pk=record.pk).exists())

        self.assertFalse(User.objects.filter(pk=doctor.pk).exists())
        self.assertFalse(User.objects.filter(pk=patient.pk).exists())
        self.assertEqual(
            list(retained_doctor.specialties.values_list('pk', flat=True)),
            [retained_specialty.pk],
        )

    def test_edit_existing_doctor_persists_changes(self):
        doctor = Doctor.objects.create(
            username='edit-doctor',
            password='unused',
            license_number='111111',
        )
        specialty = Specialty.objects.create(name='Dermatology')
        response = self.client.post(
            self.admin_url(Doctor, 'change', doctor.pk),
            {
                'username': doctor.username,
                'first_name': 'Updated',
                'last_name': 'Doctor',
                'email': 'updated-doctor@example.com',
                'license_number': '222222',
                'phone_number': '87654321',
                'specialties': [str(specialty.pk)],
                'is_active': 'on',
                'date_joined_0': doctor.date_joined.date().isoformat(),
                'date_joined_1': doctor.date_joined.strftime('%H:%M:%S'),
            },
        )

        self.assertEqual(
            response.status_code,
            302,
            getattr(response.context.get('adminform'), 'form', None).errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        doctor.refresh_from_db()
        self.assertEqual(doctor.first_name, 'Updated')
        self.assertEqual(doctor.license_number, '222222')
        self.assertEqual(doctor.phone_number, '87654321')
        self.assertIn(specialty, doctor.specialties.all())

    def test_edit_existing_patient_persists_changes(self):
        patient = Patient.objects.create(
            username='edit-patient',
            password='unused',
            national_id='11112222',
            birth_date=timezone.localdate() - timedelta(days=365),
        )
        new_birth_date = timezone.localdate() - timedelta(days=365 * 30)
        response = self.client.post(
            self.admin_url(Patient, 'change', patient.pk),
            {
                'username': patient.username,
                'first_name': 'Updated',
                'last_name': 'Patient',
                'email': 'updated-patient@example.com',
                'national_id': '22223333',
                'phone': '87654321',
                'birth_date': new_birth_date.isoformat(),
                'is_active': 'on',
                'date_joined_0': patient.date_joined.date().isoformat(),
                'date_joined_1': patient.date_joined.strftime('%H:%M:%S'),
            },
        )

        self.assertEqual(
            response.status_code,
            302,
            response.context['adminform'].form.errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        patient.refresh_from_db()
        self.assertEqual(patient.first_name, 'Updated')
        self.assertEqual(patient.national_id, '22223333')
        self.assertEqual(patient.phone, '87654321')
        self.assertEqual(patient.birth_date, new_birth_date)

    def test_create_and_edit_specialty(self):
        response = self.client.post(
            self.admin_url(Specialty, 'add'),
            {'name': 'Oncology'},
        )
        self.assertEqual(
            response.status_code,
            302,
            response.context['adminform'].form.errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        specialty = Specialty.objects.get(name='Oncology')

        response = self.client.post(
            self.admin_url(Specialty, 'change', specialty.pk),
            {'name': 'Radiology'},
        )

        self.assertEqual(response.status_code, 302)
        specialty.refresh_from_db()
        self.assertEqual(specialty.name, 'Radiology')


class AccountAdminPermissionTests(TestCase):
    def setUp(self):
        self.doctor = Doctor.objects.create(
            username='permission-doctor',
            password='unused',
            license_number='333333',
        )
        self.specialty = Specialty.objects.create(name='Permission specialty')
        self.staff = User.objects.create_user(
            username='regular-staff',
            password='Staff-password-123!',
            is_staff=True,
        )
        change_permissions = Permission.objects.filter(
            content_type__app_label=User._meta.app_label,
            codename__in=('change_user', 'change_doctor', 'change_patient'),
        )
        self.staff.user_permissions.add(*change_permissions)
        group_permissions = Permission.objects.filter(
            content_type__app_label='auth',
            codename__in=('add_group', 'change_group'),
        )
        self.staff.user_permissions.add(*group_permissions)
        self.add_user_permission = Permission.objects.get(
            content_type__app_label=User._meta.app_label,
            codename='add_user',
        )
        self.privileged_group = Group.objects.create(name='Privileged group')
        self.non_staff = User.objects.create_user(
            username='non-staff',
            password='Nonstaff-password-123!',
            is_staff=False,
        )
        self.superuser = User.objects.create_superuser(
            username='permission-root',
            password='Root-password-123!',
        )

    def admin_form_fields(self, user, model):
        request = RequestFactory().get('/admin/')
        request.user = user
        model_admin = admin.site._registry[model]
        return {
            field
            for _, options in model_admin.get_fieldsets(request, obj=self.doctor)
            for field in options['fields']
        }

    def test_regular_staff_cannot_edit_privileged_account_fields(self):
        for model in (User, Doctor, Patient):
            with self.subTest(model=model):
                fields = self.admin_form_fields(self.staff, model)
                self.assertTrue({
                    'is_staff',
                    'is_superuser',
                    'groups',
                    'user_permissions',
                }.isdisjoint(fields))

    def test_superuser_can_manage_privileged_account_fields(self):
        for model in (User, Doctor, Patient):
            with self.subTest(model=model):
                fields = self.admin_form_fields(self.superuser, model)
                self.assertTrue({
                    'is_staff',
                    'is_superuser',
                    'groups',
                    'user_permissions',
                }.issubset(fields))

    def test_staff_change_forms_do_not_expose_password_or_privilege_fields(self):
        request = RequestFactory().get('/admin/')
        request.user = self.staff
        for model in (User, Doctor, Patient):
            with self.subTest(model=model):
                model_admin = admin.site._registry[model]
                obj = self.doctor if model is not User else self.staff
                form = model_admin.get_form(request, obj=obj)
                forbidden_fields = {
                    'password',
                    'password1',
                    'password2',
                    'is_staff',
                    'is_superuser',
                    'groups',
                    'user_permissions',
                }
                self.assertTrue(
                    forbidden_fields.isdisjoint(form.base_fields),
                    {
                        'unexpected': forbidden_fields.intersection(form.base_fields),
                        'fieldsets': model_admin.get_fieldsets(request, obj=obj),
                        'readonly': model_admin.get_readonly_fields(request, obj),
                    },
                )

    def test_non_staff_cannot_access_admin(self):
        self.client.force_login(self.non_staff)
        response = self.client.get('/admin/')

        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)

    def test_group_permission_management_is_superuser_only(self):
        groups_url = reverse('admin:auth_group_changelist')
        self.client.force_login(self.staff)
        response = self.client.get(groups_url)
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.superuser)
        response = self.client.get(groups_url)
        self.assertEqual(response.status_code, 200)

    def test_staff_without_add_or_delete_permissions_is_restricted(self):
        self.client.force_login(self.staff)
        for model in (User, Doctor, Patient, Specialty):
            with self.subTest(model=model):
                add_url = reverse(
                    f'admin:{model._meta.app_label}_{model._meta.model_name}_add'
                )
                self.assertEqual(self.client.get(add_url).status_code, 403)

        delete_url = reverse(
            f'admin:{Doctor._meta.app_label}_{Doctor._meta.model_name}_delete',
            kwargs={'object_id': self.doctor.pk},
        )
        self.assertEqual(self.client.get(delete_url).status_code, 403)

    def test_regular_staff_can_edit_account_but_cannot_escalate_privileges(self):
        self.client.force_login(self.staff)
        url = reverse(
            f'admin:{Doctor._meta.app_label}_{Doctor._meta.model_name}_change',
            kwargs={'object_id': self.doctor.pk},
        )
        response = self.client.post(
            url,
            {
                'username': self.doctor.username,
                'first_name': 'StaffEdited',
                'last_name': '',
                'email': '',
                'license_number': self.doctor.license_number,
                'phone_number': '',
                'specialties': [str(self.specialty.pk)],
                'is_staff': 'on',
                'is_superuser': 'on',
                'groups': [str(self.privileged_group.pk)],
                'user_permissions': [str(self.add_user_permission.pk)],
                'date_joined_0': self.doctor.date_joined.date().isoformat(),
                'date_joined_1': self.doctor.date_joined.strftime('%H:%M:%S'),
            },
        )

        self.assertEqual(
            response.status_code,
            302,
            response.context['adminform'].form.errors
            if response.context and response.context.get('adminform')
            else response.content.decode(),
        )
        self.staff.refresh_from_db()
        self.doctor.refresh_from_db()
        self.assertEqual(self.doctor.first_name, 'StaffEdited')
        self.assertFalse(self.doctor.is_staff)
        self.assertFalse(self.doctor.is_superuser)
        self.assertFalse(self.doctor.groups.exists())
        self.assertFalse(
            self.doctor.user_permissions.filter(
                pk=self.add_user_permission.pk
            ).exists()
        )

    def test_staff_cannot_grant_privileges_to_own_account(self):
        self.client.force_login(self.staff)
        url = reverse(
            f'admin:{User._meta.app_label}_{User._meta.model_name}_change',
            kwargs={'object_id': self.staff.pk},
        )
        response = self.client.post(
            url,
            {
                'username': self.staff.username,
                'first_name': '',
                'last_name': '',
                'email': '',
                'is_active': 'on',
                'is_staff': 'on',
                'is_superuser': 'on',
                'groups': [str(self.privileged_group.pk)],
                'user_permissions': [str(self.add_user_permission.pk)],
                'date_joined_0': self.staff.date_joined.date().isoformat(),
                'date_joined_1': self.staff.date_joined.strftime('%H:%M:%S'),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.is_staff)
        self.assertFalse(self.staff.is_superuser)
        self.assertFalse(self.staff.groups.filter(
            pk=self.privileged_group.pk
        ).exists())
        self.assertFalse(self.staff.user_permissions.filter(
            pk=self.add_user_permission.pk
        ).exists())

    def test_superuser_can_open_django_password_change_form(self):
        self.client.force_login(self.superuser)
        password_route = (
            f'{User._meta.app_label}_{User._meta.model_name}_password_change'
        )
        url = reverse(
            f'admin:{password_route}',
            kwargs={'id': self.staff.pk},
        )
        change_url = reverse(
            f'admin:{User._meta.app_label}_{User._meta.model_name}_change',
            kwargs={'object_id': self.staff.pk},
        )

        response = self.client.get(change_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, url)

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="password1"')
        self.assertContains(response, 'name="password2"')
        new_password = 'Changed-password-123!'
        response = self.client.post(
            url,
            {'password1': new_password, 'password2': new_password},
        )

        self.assertEqual(response.status_code, 302)
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password(new_password))


class AuthenticationFlowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='login-user',
            password='Login-password-123!',
        )

    def test_login_page_loads_with_username_password_and_csrf_fields(self):
        response = self.client.get(reverse('login'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_valid_credentials_authenticate_and_use_configured_redirect(self):
        response = self.client.post(
            reverse('login'),
            {'username': self.user.username, 'password': 'Login-password-123!'},
        )

        self.assertRedirects(response, reverse('home'))
        self.assertEqual(
            str(self.client.session['_auth_user_id']),
            str(self.user.pk),
        )

    def test_invalid_credentials_show_form_error(self):
        response = self.client.post(
            reverse('login'),
            {'username': self.user.username, 'password': 'incorrect'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].non_field_errors())
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_safe_next_parameter_is_honored(self):
        response = self.client.post(
            reverse('login'),
            {
                'username': self.user.username,
                'password': 'Login-password-123!',
                'next': '/appointments/overview/',
            },
        )

        self.assertRedirects(
            response,
            '/appointments/overview/',
            fetch_redirect_response=False,
        )

    def test_unsafe_next_parameter_uses_configured_redirect(self):
        response = self.client.post(
            reverse('login'),
            {
                'username': self.user.username,
                'password': 'Login-password-123!',
                'next': 'https://attacker.example/',
            },
        )

        self.assertRedirects(response, reverse('home'))

    def test_logout_post_clears_session_and_uses_configured_redirect(self):
        self.user.is_staff = True
        self.user.is_superuser = True
        self.user.save(update_fields=['is_staff', 'is_superuser'])
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('admin:index')).status_code, 200)

        response = self.client.post(reverse('logout'))

        self.assertRedirects(response, reverse('login'))
        self.assertNotIn('_auth_user_id', self.client.session)
        protected_response = self.client.get(reverse('admin:index'))
        self.assertEqual(protected_response.status_code, 302)
        self.assertEqual(
            protected_response.url,
            '/admin/login/?next=/admin/',
        )

    def test_logout_get_is_rejected_without_clearing_session(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse('logout'))

        self.assertEqual(response.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_admin_pages_redirect_unauthenticated_users_to_login(self):
        response = self.client.get(reverse('admin:index'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            '/admin/login/?next=/admin/',
        )

    def test_home_shows_login_or_authenticated_account_controls(self):
        anonymous_response = self.client.get(reverse('home'))
        self.assertContains(anonymous_response, reverse('login'))
        self.assertNotContains(anonymous_response, reverse('logout'))

        self.client.force_login(self.user)
        authenticated_response = self.client.get(reverse('home'))
        self.assertContains(authenticated_response, self.user.username)
        self.assertContains(authenticated_response, reverse('logout'))
        self.assertContains(
            authenticated_response,
            'name="csrfmiddlewaretoken"',
        )

    def test_login_and_logout_posts_require_csrf_tokens(self):
        csrf_client = Client(enforce_csrf_checks=True)
        login_response = csrf_client.post(
            reverse('login'),
            {'username': self.user.username, 'password': 'Login-password-123!'},
        )
        self.assertEqual(login_response.status_code, 403)

        csrf_client.force_login(self.user)
        logout_response = csrf_client.post(reverse('logout'))
        self.assertEqual(logout_response.status_code, 403)
        self.assertIn('_auth_user_id', csrf_client.session)


class PatientRegistrationTests(TestCase):
    password = 'Registration-Strong-482!'

    def registration_data(self, **overrides):
        data = {
            'username': 'new-patient',
            'national_id': '12345678',
            'first_name': 'New',
            'last_name': 'Patient',
            'email': 'new.patient@example.com',
            'phone': '87654321',
            'birth_date': (
                timezone.localdate() - timedelta(days=365 * 25)
            ).isoformat(),
            'password1': self.password,
            'password2': self.password,
        }
        data.update(overrides)
        return data

    def test_registration_page_renders_all_fields_and_csrf(self):
        response = self.client.get(reverse('register'))

        self.assertEqual(response.status_code, 200)
        for field in (
            'username',
            'national_id',
            'first_name',
            'last_name',
            'email',
            'phone',
            'birth_date',
            'password1',
            'password2',
            'csrfmiddlewaretoken',
        ):
            with self.subTest(field=field):
                self.assertContains(response, f'name="{field}"')
        self.assertContains(response, 'method="post"')
        self.assertContains(response, reverse('login'))

    def test_valid_registration_creates_patient_with_hashed_password(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(),
        )

        self.assertRedirects(response, reverse('home'))
        patient = Patient.objects.get(username='new-patient')
        self.assertEqual(patient.national_id, '12345678')
        self.assertEqual(patient.first_name, 'New')
        self.assertEqual(patient.last_name, 'Patient')
        self.assertEqual(patient.email, 'new.patient@example.com')
        self.assertEqual(patient.phone, '87654321')
        self.assertNotEqual(patient.password, self.password)
        self.assertTrue(patient.check_password(self.password))

    def test_successful_registration_redirects_to_home(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(),
        )

        self.assertRedirects(response, reverse('home'))

    def test_successful_registration_authenticates_the_patient(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(),
        )

        patient = Patient.objects.get(username='new-patient')
        self.assertEqual(
            str(self.client.session['_auth_user_id']),
            str(patient.pk),
        )
        home_response = self.client.get(reverse('home'))
        self.assertEqual(home_response.context['user'].username, patient.username)
        self.assertTrue(home_response.context['user'].is_authenticated)

    def test_password_confirmation_mismatch_is_rejected(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(password2='Different-Password-482!'),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('password2', response.context['form'].errors)
        self.assertFalse(Patient.objects.filter(username='new-patient').exists())

    def test_django_password_validators_reject_weak_passwords(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(password1='123', password2='123'),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('password2', response.context['form'].errors)
        self.assertFalse(Patient.objects.filter(username='new-patient').exists())

    def test_duplicate_username_is_rejected(self):
        User.objects.create_user(username='new-patient', password=self.password)

        response = self.client.post(
            reverse('register'),
            self.registration_data(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('username', response.context['form'].errors)
        self.assertEqual(User.objects.filter(username='new-patient').count(), 1)

    def test_duplicate_national_id_is_rejected(self):
        Patient.objects.create(
            username='existing-patient',
            national_id='12345678',
            birth_date=timezone.localdate() - timedelta(days=1),
        )

        response = self.client.post(
            reverse('register'),
            self.registration_data(),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('national_id', response.context['form'].errors)
        self.assertFalse(Patient.objects.filter(username='new-patient').exists())

    def test_invalid_national_id_is_rejected(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(national_id='1234567a'),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('national_id', response.context['form'].errors)

    def test_invalid_phone_number_is_rejected(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(phone='1234abcd'),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('phone', response.context['form'].errors)

    def test_non_past_birth_date_is_rejected(self):
        response = self.client.post(
            reverse('register'),
            self.registration_data(
                birth_date=timezone.localdate().isoformat(),
            ),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('birth_date', response.context['form'].errors)

    def test_missing_required_fields_are_reported(self):
        response = self.client.post(reverse('register'), {})

        self.assertEqual(response.status_code, 200)
        for field in (
            'username',
            'national_id',
            'first_name',
            'last_name',
            'email',
            'phone',
            'birth_date',
            'password1',
            'password2',
        ):
            with self.subTest(field=field):
                self.assertIn(field, response.context['form'].errors)
        self.assertFalse(Patient.objects.exists())

    def test_authenticated_user_cannot_register_another_account(self):
        user = User.objects.create_user(
            username='already-logged-in',
            password=self.password,
        )
        self.client.force_login(user)

        response = self.client.get(reverse('register'))
        post_response = self.client.post(
            reverse('register'),
            self.registration_data(),
        )

        self.assertRedirects(response, reverse('home'))
        self.assertRedirects(post_response, reverse('home'))
        self.assertFalse(Patient.objects.filter(username='new-patient').exists())

    def test_get_request_does_not_create_an_account(self):
        response = self.client.get(reverse('register'))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='new-patient').exists())
        self.assertFalse(Patient.objects.exists())
