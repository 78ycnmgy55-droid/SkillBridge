# SkillBridge

SkillBridge is a Django mentoring marketplace where learners discover skills
and mentor offerings, request sessions, and exchange reviews. It includes a
server-rendered website, a Django REST Framework API, role-aware accounts and
groups, participant-protected booking workflows, in-app notifications, and
profile image uploads.

## Features

- Account registration, login/logout, learner and mentor roles, profiles, and
  role-specific dashboards. The `BOTH` role can use both learner and mentor
  capabilities.
- Skill/category catalogue, mentor directory, and mentor-managed offerings.
- Booking requests with mentor accept/reject/complete and learner cancellation
  actions; access is scoped to the relevant participants.
- Reviews for eligible completed sessions and private in-app notifications.
- REST API under `/api/` and browsable API authentication under `/api-auth/`.
- Celery and Redis support for asynchronous booking notifications.
- Profile image validation for PNG, JPEG, and WebP files up to 5 MB.

## Requirements and dependencies

- Python 3.12 or newer (the pinned Django 6.1.4 package requires Python 3.12+).
- PostgreSQL for the application database.
- Redis for background Celery workers (optional only if asynchronous processing
  is not being used locally; the notification service has a synchronous enqueue
  fallback).
- Python packages listed and pinned in `requirements.txt`, including Django,
  Django REST Framework, `django-environ`, Celery, Redis/Kombu support, Pillow,
  Psycopg, Gunicorn, and WhiteNoise.

The commands below are for a local macOS/Linux development environment and are
run from the project root.

## Install for local development

Create and activate a virtual environment, then install the pinned packages:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Copy the safe environment template and edit `.env` with local values:

```bash
cp .env.example .env
```

`config/settings.py` reads `.env` from the project root. `SECRET_KEY`,
`DB_NAME`, `DB_USER`, and `DB_PASSWORD` are required. `DEBUG`, `ALLOWED_HOSTS`,
`DB_HOST`, `DB_PORT`, and the Celery settings have defaults in the project
settings; the template documents the local values. Generate a unique local
secret key and set the database password to match the PostgreSQL role you
create. Do not put real credentials in `.env.example` or commit `.env`.

## Configure PostgreSQL

Run these SQL statements in `psql`, connected to your local PostgreSQL server
as an administrator with permission to create roles and databases. The
`CREATEDB` role attribute lets Django create a separate test database when
running the test suite:

```sql
CREATE ROLE skillbridge_local LOGIN CREATEDB PASSWORD 'choose-a-local-password';
CREATE DATABASE skillbridge_local OWNER skillbridge_local;
```

Set `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in `.env` to
match that local database and role. The default local host and port are
`localhost` and `5432`. The application uses PostgreSQL through Django's
`django.db.backends.postgresql` backend; no SQLite application configuration is
provided.

Apply the project migrations and create an administrator account:

```bash
python manage.py migrate
python manage.py createsuperuser
```

The catalogue starts empty. Before mentors can publish offerings, sign in to
`/admin/` as the administrator you created, add at least one `SkillCategory`,
then add at least one `Skill` under that category.

## Run the website and API

Start the local development server:

```bash
python manage.py runserver
```

Open `http://127.0.0.1:8000/` for the website or
`http://127.0.0.1:8000/admin/` for Django admin. The API is rooted at
`http://127.0.0.1:8000/api/`; the browsable API login is at
`http://127.0.0.1:8000/api-auth/login/`. Public catalogue reads include
categories, skills, and active offerings. Booking, review, and notification
operations require authentication and enforce role/participant permissions.

The API uses Django REST Framework's `SessionAuthentication` and
`BasicAuthentication` defaults. Session-authenticated write requests must
include a valid CSRF token. Use Basic authentication only over HTTPS. There is
no token-authentication endpoint.

### API endpoint reference

| Endpoint | Methods | Access and behavior |
| --- | --- | --- |
| `/api/categories/` | `GET` | Public category list. |
| `/api/skills/` | `GET` | Public skill list. |
| `/api/offerings/` | `GET`, `POST` | Public list of active offerings; authenticated mentors can create offerings. |
| `/api/offerings/<id>/` | `GET` | Public detail for an active offering. |
| `/api/bookings/` | `GET`, `POST` | Authenticated participants see their own bookings; learners can create bookings. |
| `/api/bookings/<id>/accept/` | `POST` | The offering's mentor can accept an eligible booking. |
| `/api/bookings/<id>/reject/` | `POST` | The offering's mentor can reject an eligible booking. |
| `/api/bookings/<id>/cancel/` | `POST` | The booking learner can cancel an eligible booking. |
| `/api/bookings/<id>/complete/` | `POST` | The offering's mentor can complete an accepted booking. |
| `/api/reviews/` | `GET`, `POST` | Authenticated users see relevant reviews; an eligible learner can review a completed booking. |
| `/api/notifications/` | `GET` | Authenticated users see their own notifications. |
| `/api/notifications/<id>/read/` | `POST` | Marks the authenticated user's own notification as read. |

There is no offering update or delete API endpoint. Website offering management
is separate from the API.

Bootstrap CSS and JavaScript are loaded from jsDelivr in the shared template,
so an internet connection is needed for those CDN assets to load.

Booking availability management, prevention of overlapping sessions, payments,
email delivery, and external calendar integration are not implemented. Booking
notifications are in-app records; they do not send email.

## Redis and Celery notifications

The local broker default is `redis://localhost:6379/0`. Make sure Redis is
installed and running; start it in one terminal with:

```bash
redis-server
```

In another terminal, activate the virtual environment and start the worker from
the project root:

```bash
celery -A config worker --loglevel=info
```

Booking notifications are queued after the booking transaction commits. If
enqueueing fails because the broker is unavailable, the service logs the error
and attempts to create the notification synchronously; a failed fallback is
also logged and raised instead of being silently discarded. Celery retries task
failures, and each booking/status event has a unique key to avoid duplicate
notifications on retry.

For optional local eager task execution, these `.env` values make Celery tasks
run synchronously instead of being sent to a worker:

```dotenv
CELERY_TASK_ALWAYS_EAGER=True
CELERY_TASK_EAGER_PROPAGATES=True
```

The project has no separate test-settings module. Booking API and website test
classes override the Celery eager settings locally, and the notification task
tests call `.apply()` directly; these tests do not require a Redis worker. Set
the optional values back to `False` when you want tasks delivered to a running
worker.

## Profile images and media

Pillow validates uploaded profile images; accepted formats are PNG, JPEG, and
WebP, with a 5 MB maximum. Django stores uploads under `MEDIA_ROOT`, which is
the project-local `media/` directory, and builds local URLs under `/media/`.
With `DEBUG=True`, `config/urls.py` adds Django's development media serving.
This is for local development only and is not a production media server.

Uploaded images are user data: back up and protect them appropriately. For
production, configure a dedicated persistent media storage/service and access
policy; this repository does not configure a production media backend. The
`accounts` profile-image migration is included with the project migrations and
is applied by `python manage.py migrate`.

## Tests and verification

Run the application checks and the focused app test suite:

```bash
python manage.py check
python manage.py test accounts.tests skills.tests bookings.tests reviews.tests notifications.tests
python -m pip check
python manage.py makemigrations --check --dry-run
```

Django's PostgreSQL test runner creates a separate test database. The configured
database role therefore needs the PostgreSQL `CREATEDB` attribute. If the role
you use for the application does not have it, run the suite against a temporary
in-memory SQLite database instead, without changing the project's normal
PostgreSQL settings:

```bash
python -c 'import os; os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings"); import config.settings as project_settings; project_settings.DATABASES["default"] = {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}; import django; django.setup(); from django.core.management import call_command; call_command("test", verbosity=2)'
```

This command runs tests against an isolated in-memory database; it does not
change the configured PostgreSQL database. A previous full-suite run using this
approach reported 62 tests passing. That is a historical result, not a
guarantee of the current test count or outcome. The migration check is a dry
run and should report no model changes; it does not apply migrations.

## Static files

The project uses WhiteNoise middleware and sets `STATIC_ROOT` to `staticfiles/`.
Collect static files when preparing a release:

```bash
python manage.py collectstatic --noinput
```

Generated static files are ignored by Git. Verify the hosting setup serves the
collected assets correctly before release; do not commit generated output.

## Production and submission checklist

This repository provides Django settings, a WSGI application, Gunicorn,
WhiteNoise, PostgreSQL, and local development media handling. It does not
include provider-specific deployment configuration or production media
storage. Before deploying to a real HTTPS host:

- Set a unique secret `SECRET_KEY`, `DEBUG=False`, and `ALLOWED_HOSTS` to the
  actual host names through the deployment environment.
- The current project settings do not provide production-ready HTTPS, HSTS, or
  secure-cookie configuration. Configure TLS at the hosting platform or trusted
  reverse proxy, then add deployment-specific Django configuration for HTTPS
  redirects, secure session/CSRF cookies, and HSTS. Do not enable HTTPS
  redirects or HSTS for local development; enable HSTS only after HTTPS works
  reliably for the production host.
- Use a persistent PostgreSQL service and production media storage; protect
  database, Redis, and media access credentials.
- Run migrations and `collectstatic` as part of the deployment process, then
  verify the deployed website, API, static assets, uploads, and background
  worker.
- Run `python manage.py check --deploy` against the production configuration
  and resolve its security warnings before exposing the service publicly.

Never commit `.env`, passwords, secret keys, private keys, credentials, local
database files, uploaded media, or generated static output. Keep `.env.example`
limited to safe placeholders and local development defaults. If a credential
is ever published, revoke or rotate it; deleting it from a later revision does
not remove it from repository history.