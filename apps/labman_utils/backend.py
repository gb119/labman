"""Authenticate Leeds accounts with Entra ID and retain delegated Microsoft Graph access."""

# Python imports
import logging

# Django imports
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured, PermissionDenied

# external imports
from django_entra_auth import signals
from django_entra_auth.backend import AdfsAuthCodeBackend
from django_entra_auth.config import provider_config, settings
from django_entra_auth.middleware import TokenLifecycleMiddleware
from requests.exceptions import RequestException

logger = logging.getLogger(__name__)
GRAPH_RESOURCE = "https://graph.microsoft.com"


class LeedsEntraBackend(AdfsAuthCodeBackend):
    """Sign in existing Labman accounts using their Leeds username."""

    def process_access_token(self, access_token, adfs_response=None, request=None):
        """Validate the Entra token and stage it for the successful Django login.

        Args:
            access_token (str):
                Entra access token issued for Labman.
            adfs_response (dict):
                Entra token response, including refresh and expiry information.
            request (HttpRequest):
                Request handling the OAuth callback.

        Returns:
            (Account):
                The active, pre-provisioned Labman account.

        Raises:
            PermissionDenied:
                If the token or account is ineligible for sign-in.

        Examples:
            The Entra code exchange calls this method with the token response.
        """
        if not access_token:
            raise PermissionDenied
        claims = self.validate_access_token(access_token)
        if not claims or claims.get("tid") != settings.TENANT_ID:
            raise PermissionDenied

        user = self.create_user(claims)
        if not user.is_active:
            raise PermissionDenied

        signals.post_authenticate.send(sender=self, user=user, claims=claims, adfs_response=adfs_response)
        user.full_clean()
        user.save()
        if request is not None and hasattr(request, "token_storage") and adfs_response:
            request.labman_entra_login = (user, access_token, adfs_response)
        return user

    def create_user(self, claims):
        """Find a pre-provisioned Labman account using the local part of the username claim.

        Args:
            claims (dict):
                Validated claims from Entra ID.

        Returns:
            (Account):
                The matching account.

        Raises:
            PermissionDenied:
                If the username claim is absent or the account does not exist.

        Examples:
            A claim of `abc123@leeds.ac.uk` looks up the Labman account `abc123`.
        """
        username = (claims.get(settings.USERNAME_CLAIM) or "").partition("@")[0].strip()
        if not username:
            raise PermissionDenied

        user_model = get_user_model()
        try:
            user = user_model.objects.get(**{user_model.USERNAME_FIELD: username})
        except user_model.DoesNotExist as error:
            raise PermissionDenied from error
        if not user.password:
            user.set_unusable_password()
        return user

    def get_obo_access_token(self, access_token):
        """Exchange a Labman access token for a delegated Graph token using a POST.

        Args:
            access_token (str):
                Entra access token issued for Labman.

        Returns:
            (str):
                The delegated Microsoft Graph access token.

        Examples:
            Token storage and refresh call this method with the current Labman access token.
        """
        data = {
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "client_id": settings.CLIENT_ID,
            "client_secret": settings.CLIENT_SECRET,
            "assertion": access_token,
            "requested_token_use": "on_behalf_of",
            "resource": GRAPH_RESOURCE,
        }
        response = provider_config.session.post(provider_config.token_endpoint, data=data, timeout=settings.TIMEOUT)
        response.raise_for_status()
        return response.json()["access_token"]


class LeedsTokenLifecycleMiddleware(TokenLifecycleMiddleware):
    """Store and refresh Entra tokens using Labman's database sessions."""

    def __init__(self, get_response):
        if django_settings.SESSION_ENGINE != "django.contrib.sessions.backends.db":
            raise ImproperlyConfigured("Labman requires database sessions for Entra token storage.")
        self.get_response = get_response
        self.backend = LeedsEntraBackend()

    def __call__(self, request):
        response = super().__call__(request)
        login = getattr(request, "labman_entra_login", None)
        if login is not None:
            user, access_token, token_response = login
            # Django may rotate or flush the session during login. Store tokens in the resulting session.
            if request.user is user:
                self.backend.store_tokens(request, access_token, token_response)
                graph_token = self.backend.get_session_obo_access_token(request)
                if graph_token:
                    self._update_employee_number(user, graph_token)
        return response

    @staticmethod
    def _update_employee_number(user, graph_token):
        """Update the account's employee number when Graph supplies one."""
        try:
            response = provider_config.session.get(
                f"{GRAPH_RESOURCE}/v1.0/me",
                params={"$select": "employeeId"},
                headers={"Authorization": f"Bearer {graph_token}"},
                timeout=settings.TIMEOUT,
            )
            response.raise_for_status()
            employee_id = response.json().get("employeeId")
            if employee_id:
                user.number = int(employee_id)
                user.save(update_fields=["number"])
        except (RequestException, ValueError):
            logger.warning("Could not update the employee number from Microsoft Graph.")
