from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.contrib.auth.forms import UserChangeForm
from django.urls import path, reverse
from django.utils.html import format_html

from AccountApp.models import Doctor, Patient, Specialty, User


USER_FIELDSETS = tuple(
    (
        name,
        {
            **options,
            'fields': tuple(
                field for field in options['fields']
                if field != 'password'
            ),
        },
    )
    for name, options in UserAdmin.fieldsets
)

PRIVILEGE_FIELDS = {
    'is_staff',
    'is_superuser',
    'groups',
    'user_permissions',
}


def account_fieldsets(*extra_fieldsets, allow_privilege_management=False):
    source_fieldsets = UserAdmin.fieldsets if allow_privilege_management else USER_FIELDSETS
    filtered_fieldsets = []
    for name, options in source_fieldsets:
        fields = tuple(
            field for field in options['fields']
            if field != 'password'
            and (
                allow_privilege_management
                or field not in PRIVILEGE_FIELDS
            )
        )
        if fields:
            filtered_fieldsets.append((name, {**options, 'fields': fields}))
    return tuple(filtered_fieldsets) + extra_fieldsets


class AccountUserChangeForm(UserChangeForm):
    password = None

    class Meta(UserChangeForm.Meta):
        exclude = ('password',)


class AccountUserAdmin(UserAdmin):
    form = AccountUserChangeForm
    extra_fieldsets = ()
    readonly_fields = ('password_change_link',)

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            return self.add_fieldsets

        fieldsets = account_fieldsets(
            *self.extra_fieldsets,
            allow_privilege_management=request.user.is_superuser,
        )
        return fieldsets + (
            ('Password management', {'fields': ('password_change_link',)}),
        )

    def get_urls(self):
        info = (self.opts.app_label, self.opts.model_name)
        password_url = path(
            '<id>/password/',
            self.admin_site.admin_view(self.user_change_password),
            name='%s_%s_password_change' % info,
        )
        return [password_url] + super(UserAdmin, self).get_urls()

    @admin.display(description='Password')
    def password_change_link(self, obj):
        url = reverse(
            'admin:%s_%s_password_change' % (
                self.opts.app_label,
                self.opts.model_name,
            ),
            kwargs={'id': obj.pk},
        )
        return format_html('<a href="{}">Change password</a>', url)


@admin.register(User)
class CustomUserAdmin(AccountUserAdmin):
    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'is_staff',
        'is_active',
    )
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'groups')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    ordering = ('username',)


@admin.register(Doctor)
class DoctorAdmin(AccountUserAdmin):
    extra_fieldsets = (
        ('Doctor details', {
            'fields': ('license_number', 'phone_number', 'specialties'),
        }),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Personal information', {'fields': ('first_name', 'last_name', 'email')}),
        ('Doctor details', {'fields': ('license_number', 'phone_number', 'specialties')}),
    )
    list_display = (
        'username',
        'first_name',
        'last_name',
        'email',
        'license_number',
        'phone_number',
        'is_active',
    )
    list_filter = ('is_active', 'specialties')
    search_fields = (
        'username',
        'first_name',
        'last_name',
        'email',
        'license_number',
        'phone_number',
    )
    ordering = ('last_name', 'first_name', 'username')


@admin.register(Patient)
class PatientAdmin(AccountUserAdmin):
    extra_fieldsets = (
        ('Patient details', {'fields': ('national_id', 'phone', 'birth_date')}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Personal information', {'fields': ('first_name', 'last_name', 'email')}),
        ('Patient details', {'fields': ('national_id', 'phone', 'birth_date')}),
    )
    list_display = (
        'username',
        'first_name',
        'last_name',
        'email',
        'national_id',
        'phone',
        'birth_date',
        'is_active',
    )
    list_filter = ('is_active', 'birth_date')
    search_fields = (
        'username',
        'first_name',
        'last_name',
        'email',
        'national_id',
        'phone',
    )
    ordering = ('last_name', 'first_name', 'username')


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ('name',)
    list_filter = ('name',)
    search_fields = ('name',)
    ordering = ('name',)


class SecureGroupAdmin(GroupAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


admin.site.unregister(Group)
admin.site.register(Group, SecureGroupAdmin)
