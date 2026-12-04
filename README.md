# Plexus Electro CRM

A Django project for Plexus Electro's CRM.

## Setup

From this directory, create and activate a virtual environment, then install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Apply database migrations and start the development server:

```powershell
python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000/> to access the development server. The `crm` Django app is registered and ready for CRM features.

## Registration and password reset

Users can register at `/register/`. Passwords are stored by Django's authentication
system using its password hashing; the registration profile stores the user's name
and email. Password resets use a short-lived, single-use OTP sent to the registered
email address.

For local development, the default email backend writes messages to the runserver
console. To send email through SMTP, configure these environment variables before
starting Django:

```powershell
$env:EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
$env:EMAIL_HOST = 'smtp.example.com'
$env:EMAIL_PORT = '587'
$env:EMAIL_USE_TLS = 'true'
$env:EMAIL_HOST_USER = 'your-smtp-user'
$env:EMAIL_HOST_PASSWORD = 'your-smtp-password'
$env:DEFAULT_FROM_EMAIL = 'crm@example.com'
```

Keep SMTP credentials in environment variables or a secret manager, not in source
control.
