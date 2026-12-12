
import django.core.validators
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('AccountApp', '0001_initial'),
    ]

    operations = [

        # 1. Remove the old ManyToMany relationship first.
        migrations.RemoveField(
            model_name='doctor',
            name='specialies',
        ),

        # 2. Remove the old Specialty model (which inherited from User).
        migrations.DeleteModel(
            name='Specialty',
        ),

        # 3. Create Specialty as an independent model.
        migrations.CreateModel(
            name='Specialty',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                (
                    'name',
                    models.CharField(
                        max_length=100,
                        unique=True,
                    ),
                ),
            ],
            options={
                'ordering': ['name'],
            },
        ),

        # 4. Recreate the ManyToMany relationship.
        migrations.AddField(
            model_name='doctor',
            name='specialties',
            field=models.ManyToManyField(
                related_name='doctors',
                to='AccountApp.specialty',
            ),
        ),

        # 5. Rename Patient's phone field without losing its data.
        migrations.RenameField(
            model_name='patient',
            old_name='phone_number',
            new_name='phone',
        ),

        # 6. Update Doctor's license number.
        migrations.AlterField(
            model_name='doctor',
            name='license_number',
            field=models.CharField(
                max_length=6,
                unique=True,
                validators=[
                    django.core.validators.MinLengthValidator(6)
                ],
            ),
        ),

        # 7. Update Doctor's phone number.
        migrations.AlterField(
            model_name='doctor',
            name='phone_number',
            field=models.CharField(
                blank=True,
                max_length=8,
                null=True,
                validators=[
                    django.core.validators.RegexValidator(
                        message='Phone number must contain exactly 8 digits',
                        regex='^\\d{8}$',
                    )
                ],
            ),
        ),

        # 8. Update Patient's national ID.
        migrations.AlterField(
            model_name='patient',
            name='national_id',
            field=models.CharField(
                max_length=8,
                unique=True,
                validators=[
                    django.core.validators.MinLengthValidator(8),
                    django.core.validators.RegexValidator(
                        message='National ID must contain exactly 8 digits',
                        regex='^\\d{8}$',
                    ),
                ],
            ),
        ),
    ]
