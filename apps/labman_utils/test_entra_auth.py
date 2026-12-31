"""Cover Entra login and Graph token persistence through Django's HTTP endpoints."""

# Python imports
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

# Django imports
from django.conf import settings as django_settings
from django.contrib.auth import SESSION_KEY, get_user_model
from django.contrib.sessions.models import Session
from django.urls import reverse

# external imports
import jwt
import pytest
from django_entra_auth.config import (
    provider_config,
    settings as entra_settings,
)
from labman_utils.backend import LeedsEntraBackend

pytestmark = pytest.mark.django_db

ENTRA_BACKEND = "labman_utils.backend.LeedsEntraBackend"
TOKEN_MIDDLEWARE = "labman_utils.backend.LeedsTokenLifecycleMiddleware"


@pytest.fixture(autouse=True)
def configure_entra(settings):
    """Enable the production backend and token middleware for callback tests."""
    settings.AUTHENTICATION_BACKENDS = [ENTRA_BACKEND, *settings.AUTHENTICATION_BACKENDS]
    auth_middleware = settings.MIDDLEWARE.index("django.contrib.auth.middleware.AuthenticationMiddleware")
    settings.MIDDLEWARE = [
        *settings.MIDDLEWARE[: auth_middleware + 1],
        TOKEN_MIDDLEWARE,
        *settings.MIDDLEWARE[auth_middleware + 1 :],
    ]


def test_graph_token_follows_account_switch_refresh_and_logout(client):
    """Keep the encrypted Graph token with the logged-in account's database session."""
    account = get_user_model().objects.create_user(username="abc123")
    previous_account = get_user_model().objects.create_user(username="previous")
    client.force_login(previous_account, backend="django.contrib.auth.backends.ModelBackend")
    previous_session_key = client.session.session_key
    backend = LeedsEntraBackend()
    callback = reverse("django_entra_auth:callback")
    claims = {"tid": entra_settings.TENANT_ID, "upn": "abc123@leeds.ac.uk"}
    token_expiry = datetime.now() + timedelta(hours=1)
    graph_token = jwt.encode({"exp": token_expiry.timestamp()}, "test-token-signing-key-for-expiry")
    refreshed_token = jwt.encode(
        {"exp": (token_expiry + timedelta(hours=1)).timestamp()}, "test-token-signing-key-for-expiry"
    )
    entra_token_response = {"access_token": "labman-token", "refresh_token": "refresh-token", "expires_in": 3600}
    refreshed_response = {**entra_token_response, "access_token": "new-labman-token"}

    with (
        patch.object(LeedsEntraBackend, "validate_access_token", return_value=claims),
        patch.object(provider_config, "load_config"),
        patch.object(provider_config, "token_endpoint", "https://login.microsoftonline.com/test/oauth2/token"),
        patch.object(
            provider_config.session,
            "post",
            side_effect=[
                Mock(status_code=200, json=lambda: entra_token_response),
                Mock(json=lambda: {"access_token": graph_token}),
                Mock(status_code=200, json=lambda: refreshed_response),
                Mock(json=lambda: {"access_token": refreshed_token}),
            ],
        ) as token_request,
        patch.object(provider_config.session, "get", return_value=Mock(json=lambda: {"employeeId": "12345"})) as graph,
    ):
        response = client.get(callback, {"code": "test-code"})
        assert response.status_code == 302
        session_key = response.cookies[django_settings.SESSION_COOKIE_NAME].value
        assert session_key != previous_session_key
        assert not Session.objects.filter(pk=previous_session_key).exists()

        session = Session.objects.get(pk=session_key).get_decoded()
        assert session[SESSION_KEY] == str(account.pk)
        assert session[backend.OBO_ACCESS_TOKEN_KEY] != graph_token
        assert backend.get_session_obo_access_token(response.wsgi_request) == graph_token
        assert token_request.call_args_list[1].kwargs["data"]["resource"] == "https://graph.microsoft.com"
        assert token_request.call_args_list[1].kwargs["data"]["assertion"] == "labman-token"
        assert graph.call_args.kwargs["headers"]["Authorization"] == f"Bearer {graph_token}"
        account.refresh_from_db()
        assert account.number == 12345

        stored_session = client.session
        stored_session[backend.TOKEN_EXPIRES_AT_KEY] = datetime.now().isoformat()
        stored_session.save()

        # The next request runs the lifecycle middleware before the view.
        response = client.get(callback)
        assert response.status_code == 400  # No authorization code on this request.
        assert token_request.call_args_list[2].kwargs["data"]["grant_type"] == "refresh_token"
        assert token_request.call_args_list[3].kwargs["data"]["assertion"] == "new-labman-token"
        session = Session.objects.get(pk=session_key).get_decoded()
        assert backend.decrypt_token(session[backend.OBO_ACCESS_TOKEN_KEY]) == refreshed_token

        response = client.post(reverse("core_logout"))
        assert response.status_code == 302
        assert not Session.objects.filter(pk=session_key).exists()


@pytest.mark.parametrize(
    ("tenant", "username"),
    [
        ("wrong-tenant", "active"),
        (entra_settings.TENANT_ID, "missing"),
        (entra_settings.TENANT_ID, "disabled"),
        (entra_settings.TENANT_ID, None),
    ],
)
def test_rejected_login_does_not_request_or_store_graph_token(client, tenant, username):
    """Reject unknown, inactive, and other-tenant accounts before requesting Graph access."""
    get_user_model().objects.create_user(username="active")
    get_user_model().objects.create_user(username="disabled", is_active=False)
    claims = {"tid": tenant, "upn": f"{username}@leeds.ac.uk" if username else None}
    with (
        patch.object(LeedsEntraBackend, "validate_access_token", return_value=claims),
        patch.object(LeedsEntraBackend, "exchange_auth_code", return_value={"access_token": "labman-token"}),
        patch.object(provider_config, "load_config"),
        patch.object(LeedsEntraBackend, "get_obo_access_token") as graph,
    ):
        response = client.get(reverse("django_entra_auth:callback"), {"code": "test-code"})
    assert response.status_code == 401
    graph.assert_not_called()
    assert not Session.objects.exists()
