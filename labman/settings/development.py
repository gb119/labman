"""Provide development functionality for the labman.settings package."""

# Python imports

# app imports
# project imports
from .common import *

try:
    # app imports
    from .secrets import DATABASES  # pylint: disable=unused-import
except ImportError:
    # Provide default DATABASES configuration if secrets.py is not available
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(PROJECT_ROOT_PATH / "run" / "db.sqlite3"),
        }
    }

# uncomment the following line to include i18n
# from .i18n import *


# ##### DEBUG CONFIGURATION ###############################
DEBUG = True

# allow all hosts during development
ALLOWED_HOSTS = ["*"]

# adjust the minimal login
LOGIN_URL = "core_login"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "core_login"

# The Entra URLconf needs identifiers even when using local password login.
ENTRA_AUTH = {
    **ENTRA_AUTH,
    **{key: ENTRA_AUTH[key] or "unconfigured" for key in ("CLIENT_ID", "TENANT_ID", "RELYING_PARTY_ID", "AUDIENCE")},
}


# ##### APPLICATION CONFIGURATION #########################

INSTALLED_APPS = DEFAULT_APPS
