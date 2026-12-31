# LabMan - Laboratory Management System

[![Codacy Badge](https://app.codacy.com/project/badge/Grade/a8c75bac3a344a5e8ca12e14e4b7255d)](https://app.codacy.com/gh/gb119/labman/dashboard?utm_source=gh&utm_medium=referral&utm_content=&utm_campaign=Badge_grade)
[![Codacy Badge](https://app.codacy.com/project/badge/Coverage/a8c75bac3a344a5e8ca12e14e4b7255d)](https://app.codacy.com/gh/gb119/labman/dashboard?utm_source=gh&utm_medium=referral&utm_content=&utm_campaign=Badge_coverage)
[![Tests](https://github.com/gb119/labman/actions/workflows/tests.yml/badge.svg)](https://github.com/gb119/labman/actions/workflows/tests.yml)

A Django-based laboratory management system for managing equipment, bookings, users,
and costs in research facilities.

## Code quality and coverage reports

Codacy analyses this repository through its GitHub integration; the retired `codacy`
npm CLI is not required. The current code-quality and coverage results are available
from the [LabMan Codacy dashboard](https://app.codacy.com/gh/gb119/labman/dashboard).
The badges above show the latest grade and coverage recorded by Codacy.

The `Tests` GitHub Actions workflow produces and collects coverage for every push and
pull request to a supported branch:

1. Pytest generates `coverage.xml` using `pytest-cov`.
2. GitHub Actions stores the file as the `coverage-report` workflow artifact for 30
   days. Open the relevant [Tests workflow run](https://github.com/gb119/labman/actions/workflows/tests.yml)
   and download it from the **Artifacts** section when the raw XML report is required.
3. The pinned `codacy-coverage-reporter-action` submits the same file to Codacy when
   the repository's `CODACY_PROJECT_TOKEN` secret is configured.

To generate the same report locally, activate the project's Django environment and run:

```shell
pytest --reuse-db --cov=apps --cov-report=term-missing --cov-report=xml
```

This writes `coverage.xml` in the repository root. Local reports are not submitted to
Codacy automatically; normal collection and submission are handled by GitHub Actions.

## Overview

LabMan is a comprehensive web application designed to help research laboratories
manage their resources, equipment, and users efficiently. Built on Django 4.x with
PostgreSQL, it provides a complete solution for equipment booking, user management,
cost tracking, and hierarchical organisation of laboratory resources.

A key feature is the management of safety documentation including risk assessments
and standard operating procedures (SOPs). Users must acknowledge having read all
required safety documents before being granted equipment booking rights, ensuring
compliance with laboratory safety protocols.

## Key Features

### Equipment Management

- **Equipment tracking**: Comprehensive equipment database with detailed
  specifications
- **Location management**: Hierarchical organisation of physical locations
  (buildings, rooms, sub-locations)
- **Equipment booking**: Sophisticated booking system with time slots and user permissions
- **User lists**: Manage equipment access permissions and user roles

### Booking System

- **Booking policies**: Flexible rules for who can book equipment and when
- **Time quantisation**: Configure booking time slots and minimum/maximum durations
- **Role-based access**: Different booking permissions based on user roles
- **Shift management**: Define time periods for equipment availability

### Cost Management

- **Cost centres**: Hierarchical cost centre structure for financial tracking
- **Charging rates**: Multiple rate structures for different users and equipment
- **Chargeable items**: Track costs associated with equipment usage
- **Financial reporting**: Monitor equipment usage costs

### User Management

- **Account system**: Extended user accounts with laboratory-specific attributes
- **Research groups**: Organise users into research groups
- **Role hierarchy**: Trainee, User, Advanced User, Instructor, and Manager roles
- **Microsoft authentication**: Microsoft Entra ID sign-in via OAuth 2.0

### Safety and Compliance

- **Risk assessments**: Manage and track risk assessments for equipment and
  procedures
- **Standard operating procedures**: Attach SOPs and safety documentation to
  equipment
- **Document sign-off**: Users must acknowledge reading safety documents before
  booking
- **Compliance tracking**: Monitor which users have completed required document
  reviews
- **Document versioning**: Track document updates and user acknowledgements

### Additional Features

- **Photo management**: Equipment and location photos via Photologue
- **RESTful API**: Django REST Framework integration for programmatic access
- **Import/Export**: Bulk data import and export capabilities

## Technology Stack

- **Framework**: Django 4.x
- **Database**: PostgreSQL with PostGIS support
- **Python**: 3.13
- **Authentication**: Microsoft Entra ID via django-entra-auth
- **Frontend**: Bootstrap 5, HTMX for dynamic interactions
- **Tree structures**: django-mptt for hierarchical models
- **Static files**: WhiteNoise for efficient static file serving
- **Rich text editing**: TinyMCE for content management
- **API**: Django REST Framework

## Project Structure

```text
labman/
├── apps/                   # Django applications
│   ├── accounts/          # User accounts and research groups
│   ├── autocomplete/      # Autocomplete widgets
│   ├── bookings/          # Equipment booking system
│   ├── costings/          # Cost centres and charging rates
│   ├── equipment/         # Equipment and location models
│   ├── htmx_views/        # HTMX-powered views
│   └── labman_utils/      # Shared utilities and base models
├── configs/               # Server configuration files
├── fixtures/              # Initial data fixtures
├── labman/                # Main Django project
│   ├── settings/          # Split settings (common, development, production)
│   ├── api.py            # REST API configuration
│   └── urls.py           # URL routing
├── static/                # Static assets
├── templates/             # Django templates
└── manage.py              # Django management script
```

## Installation

### Prerequisites

- Python 3.13
- PostgreSQL database
- Conda or Mamba (recommended) or pip

### Using Conda/Mamba (Recommended)

```bash
# Create and activate environment
mamba env create -f environment.yaml
conda activate django

# Set up database (PostgreSQL)
# Configure database credentials in labman/settings/secrets.py

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Collect static files
python manage.py collectstatic

# Run development server
python manage.py runserver
```

### Using pip

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements/development.txt

# Follow remaining steps from conda installation
```

## Configuration

### Settings

The project uses split settings:

- `labman/settings/common.py`: Shared settings
- `labman/settings/development.py`: Development-specific settings
- `labman/settings/production.py`: Production-specific settings

### Secrets Management

Create `labman/settings/secrets.py` for sensitive configuration:

```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'labman_db',
        'USER': 'labman_user',
        'PASSWORD': 'your_password',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

### Microsoft Authentication

Configure the Entra app registration with the Labman web redirect URI `https://<labman-host>/oauth2/callback`
and the delegated Microsoft Graph `User.Read` permission. Keep Labman's API configured as the resource for sign-in.

Set `ENTRA_TENANT_ID`, `ENTRA_CLIENT_ID`, and `ENTRA_CLIENT_SECRET` in the Labman service environment.
Set `ENTRA_RELYING_PARTY_ID` or `ENTRA_AUDIENCE` if the API resource identifier or access-token audience
differs from the client ID.

Labman stores the encrypted delegated Graph token in its database-backed Django session. Server-side code can
retrieve it with `request.token_storage.get_session_obo_access_token(request)`. Existing Entra users sign in again
after upgrading so Django can create a session with the new backend and token.

## Usage

### Admin Interface

Access the admin interface at `/riaradh/` (requires superuser account).

### Main Features

- **Equipment booking**: Navigate to equipment listings and select time slots
- **Safety compliance**: Review and sign off on risk assessments and SOPs before
  booking
- **User management**: Manage users, roles, and research groups via admin
- **Document tracking**: Upload and version control safety documents and
  procedures
- **Cost tracking**: Set up cost centres and rates for equipment usage

## Development

### Running Tests

The test suite uses PostgreSQL-specific fields and therefore requires an isolated
PostgreSQL database. Create it once on a development server, owned by the same
database account used by the application:

```bash
sudo -u postgres createdb --owner=labman labman_test
```

The application account does not need the PostgreSQL `CREATEDB` privilege. The
test settings read the local connection from `labman/settings/secrets.py`; the
database name can be overridden with `POSTGRES_TEST_DB`.

Install the test dependencies and run the suite against the pre-provisioned
database:

```bash
python -m pip install -r requirements/testing.txt
make test
```

GitHub Actions provisions an ephemeral `labman_test` database through its
PostgreSQL service container and uses the same `pytest --reuse-db` workflow.

To run a subset:

```bash
pytest --reuse-db apps/bookings/tests.py
```

### Code Quality

```bash
# Format code
black .
isort .
djhtml templates/

# Check spelling
codespell
```

### Database Migrations

```bash
# Create migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Show migration status
python manage.py showmigrations
```

## Deployment

### Production Checklist

1. Set `DEBUG = False` in production settings
2. Configure proper `SECRET_KEY`
3. Set up SSL/TLS certificates
4. Configure `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`
5. Use production database (PostgreSQL)
6. Set up static file serving
7. Configure logging
8. Enable security settings (see `production.py`)

### WSGI Deployment

The project includes WSGI configuration for deployment with Gunicorn or Apache/mod_wsgi.

```bash
# Using Gunicorn
gunicorn labman.wsgi:application --bind 0.0.0.0:8000
```

## Contributing

This is a research facility management system. Contributions should:

- Follow PEP 8 style guidelines
- Include docstrings (Google style)
- Use British English in documentation
- Pass all existing tests
- Include tests for new features

## License

MIT License - see LICENSE file for details.

Copyright (c) 2024 Gavin Burnell

## Authors

- **Gavin Burnell** - Primary maintainer
- Built on django-project-skeleton by Mischback

## Support

For issues and questions:

- Check the issue tracker on GitHub
- Review inline code documentation
- Contact laboratory administrators

## Acknowledgements

- Based on django-project-skeleton
- Uses django-mptt for hierarchical structures
- Integrates with University of Leeds authentication systems
