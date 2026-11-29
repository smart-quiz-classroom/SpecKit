"""Server-side access to Google Sheets through a service account (D-027).

The Teacher never signs in to Google. They paste a spreadsheet link whose
general access is "Anyone with the link: Editor", and the server reads and
writes it with a service account. The service account key file lives outside
the repository; its path comes from GOOGLE_SERVICE_ACCOUNT_FILE (for example
in the git-ignored .env file) and the key is never sent to the browser.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings

from apps.guided_notes.exceptions import GoogleNotConfigured
from apps.guided_notes.google_sheets import SCOPES, SheetsClient

SETUP_HINT = "請依 README 的「Google Cloud 設定」建立服務帳號，並在 .env 設定 GOOGLE_SERVICE_ACCOUNT_FILE 後重新啟動伺服器。"


def service_account_file() -> str:
    return getattr(settings, "GOOGLE_SERVICE_ACCOUNT_FILE", "") or ""


def configured() -> bool:
    path = service_account_file()
    return bool(path) and Path(path).is_file()


def service_account_email() -> str:
    """The service account's address, shown so a Teacher can also share a sheet with it."""
    if not configured():
        return ""
    try:
        return str(json.loads(Path(service_account_file()).read_text(encoding="utf-8")).get("client_email", ""))
    except (OSError, ValueError):
        return ""


def get_client() -> SheetsClient:
    """Return a Sheets client authorized as the service account."""
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account

    if not configured():
        raise GoogleNotConfigured("尚未設定 Google 服務帳號。" + SETUP_HINT)
    try:
        credentials = service_account.Credentials.from_service_account_file(service_account_file(), scopes=SCOPES)
    except (OSError, ValueError, KeyError) as exc:
        raise GoogleNotConfigured("Google 服務帳號的金鑰檔無法讀取或格式不正確。" + SETUP_HINT) from exc
    return SheetsClient(AuthorizedSession(credentials))
