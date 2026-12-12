# Django Medical Cabinet

A Django 5.2 medical cabinet application with an administrator back office for
users, doctors, patients, specialties, and appointments.

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)

## Local setup

From the project directory, synchronize the locked dependencies:

```powershell
uv sync
```

For local development, `DJANGO_DEBUG` defaults to `true`. If no
`DJANGO_SECRET_KEY` is set, Django generates a temporary development key when
settings load. Set a stable secret through the environment when needed; never
commit it:

```powershell
$env:DJANGO_SECRET_KEY = "your-local-secret"
```

Apply migrations, create an administrator, and start the development server:

```powershell
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Open <http://127.0.0.1:8000/admin/> and sign in with the administrator account.
Set `DJANGO_DEBUG=false` and provide `DJANGO_SECRET_KEY` for non-development
settings; the application refuses to start without a secret when debug is
disabled.

## Data and migrations

The configured SQLite database is `3A9.sqlite3` in the project directory.
Database files, local uploads, and credentials are excluded from Git. Keep the
existing database and migration history intact; database migrations are stored
in each app's `migrations/` directory.

## Administration

The Django Admin provides create, list/detail, update, and delete workflows for
users, doctors, patients, specialties, and appointments. Doctor and patient
records extend the custom user model. Doctors can have multiple specialties;
appointments reference a doctor and patient, enforce future dates on create or
date changes, and prevent duplicate appointments for a doctor at one time.

## Tests and checks

```powershell
uv run python manage.py check
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py test AccountApp AppointmentApp
```

The Django test runner uses its isolated test database; these tests do not
populate the local SQLite database.