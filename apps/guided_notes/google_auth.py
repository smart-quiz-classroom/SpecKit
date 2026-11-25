"""OAuth 2.0 authorization of the Teacher's Google account (web server flow).

The Teacher connects once per login session. The resulting credentials stay
only in that server-side session (the django_session table in the local
SQLite database), are never sent to the browser, and are discarded on sign
out or when the Teacher disconnects. The OAuth client secret file is read
from the path in GOOGLE_OAUTH_CLIENT_SECRETS_FILE and is never committed.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings

from apps.guided_notes.exceptions import GoogleNotConnected, GoogleSheetsError
from apps.guided_notes.google_sheets import SCOPES, SheetsClient

CREDENTIALS_KEY = "google_oauth_credentials"
STATE_KEY = "google_oauth_state"
VERIFIER_KEY = "google_oauth_code_verifier"
NEXT_KEY = "google_oauth_next"


def oauth_configured() -> bool:
    path = getattr(settings, "GOOGLE_OAUTH_CLIENT_SECRETS_FILE", "")
    return bool(path) and Path(path).is_file()


def _allow_local_http(redirect_uri: str) -> None:
    # oauthlib refuses http:// callbacks; Google permits them for loopback
    # addresses, and this project only runs locally.
    if urlsplit(redirect_uri).hostname in {"127.0.0.1", "localhost"}:
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
    # Google lets the user untick individual permissions. Accept the token
    # instead of failing, then check the granted scopes explicitly.
    os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")


def build_flow(state=None):
    from google_auth_oauthlib.flow import Flow

    if not oauth_configured():
        raise GoogleSheetsError(
            "Google sign-in is not configured. Set GOOGLE_OAUTH_CLIENT_SECRETS_FILE (see README)."
        )
    redirect_uri = settings.GOOGLE_OAUTH_REDIRECT_URI
    _allow_local_http(redirect_uri)
    return Flow.from_client_secrets_file(
        settings.GOOGLE_OAUTH_CLIENT_SECRETS_FILE, scopes=SCOPES, state=state, redirect_uri=redirect_uri
    )


def begin_authorization(request, next_url: str) -> str:
    flow = build_flow()
    url, state = flow.authorization_url(access_type="offline", prompt="consent")
    request.session[STATE_KEY] = state
    request.session[VERIFIER_KEY] = flow.code_verifier
    request.session[NEXT_KEY] = next_url
    return url


def finish_authorization(request) -> str:
    """Exchange the callback code for credentials; return where to continue."""
    state = request.session.pop(STATE_KEY, None)
    verifier = request.session.pop(VERIFIER_KEY, None)
    next_url = request.session.pop(NEXT_KEY, None)
    if not state or request.GET.get("state") != state:
        raise GoogleSheetsError("Google sign-in could not be verified. Try connecting again.")
    if request.GET.get("error"):
        raise GoogleSheetsError("Google sign-in was cancelled or denied.")
    flow = build_flow(state=state)
    flow.code_verifier = verifier
    try:
        flow.fetch_token(authorization_response=request.build_absolute_uri())
    except Exception as exc:  # oauthlib raises several unrelated error types.
        raise GoogleSheetsError("Google sign-in failed. Try connecting again.") from exc
    stored = json.loads(flow.credentials.to_json())
    stored["scopes"] = _granted_scopes(flow)
    if not set(SCOPES) <= set(stored["scopes"]):
        raise GoogleNotConnected(
            "Some access was not granted. Connect again and allow all requested access "
            "(edit spreadsheets and see your Google Drive file list)."
        )
    request.session[CREDENTIALS_KEY] = json.dumps(stored)
    return next_url


def _granted_scopes(flow) -> list[str]:
    """Scopes Google actually granted (the token's ``scope`` field)."""
    token = getattr(getattr(flow, "oauth2session", None), "token", None) or {}
    granted = token.get("scope")
    if isinstance(granted, str):
        granted = granted.split()
    return list(granted) if granted else list(SCOPES)


def is_connected(request) -> bool:
    return CREDENTIALS_KEY in request.session


def disconnect(request) -> None:
    for key in (CREDENTIALS_KEY, STATE_KEY, VERIFIER_KEY, NEXT_KEY):
        request.session.pop(key, None)


def client_for_request(request) -> SheetsClient:
    """Return a Sheets client authorized as the signed-in Teacher."""
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2.credentials import Credentials

    stored = request.session.get(CREDENTIALS_KEY)
    if not stored:
        raise GoogleNotConnected("Connect your Google account first.")
    info = json.loads(stored)
    granted = set(info.get("scopes") or SCOPES)
    if not set(SCOPES) <= granted:
        # Connected before a scope was added, or a permission was unticked.
        raise GoogleNotConnected(
            "Reconnect your Google account and allow all requested access "
            "(edit spreadsheets and see your Google Drive file list)."
        )
    credentials = Credentials.from_authorized_user_info(info, SCOPES)
    return SheetsClient(AuthorizedSession(credentials))
