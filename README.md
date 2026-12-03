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
