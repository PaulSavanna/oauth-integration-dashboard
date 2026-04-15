from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import timedelta

from fastapi import HTTPException

from backend.config import Settings
from backend.repositories import DashboardRepository
from backend.utils import is_expired, now_iso, utc_now


@dataclass(frozen=True)
class MockAccount:
    account_id: str
    account_name: str


DEFAULT_ACCOUNT = MockAccount(account_id="acc-demo-001", account_name="Demo Workspace")


def create_state(settings: Settings, repository: DashboardRepository, redirect_uri: str) -> str:
    state = secrets.token_urlsafe(24)
    created_at = now_iso()
    expires_at = (utc_now() + timedelta(minutes=settings.oauth_state_ttl_minutes)).isoformat()
    repository.create_oauth_state(
        state=state,
        redirect_uri=redirect_uri,
        created_at=created_at,
        expires_at=expires_at,
    )
    return state


def validate_oauth_state(
    repository: DashboardRepository,
    state: str,
    *,
    redirect_uri: str | None = None,
) -> object:
    state_row = repository.get_oauth_state(state)
    if state_row is None:
        raise HTTPException(status_code=400, detail="Invalid OAuth state.")
    if is_expired(state_row["expires_at"]):
        repository.delete_oauth_state(state)
        raise HTTPException(status_code=400, detail="OAuth state has expired.")
    if redirect_uri is not None and state_row["redirect_uri"] != redirect_uri:
        raise HTTPException(status_code=400, detail="OAuth redirect URI mismatch.")
    return state_row


def create_authorization_code(
    settings: Settings,
    repository: DashboardRepository,
    *,
    state: str,
    client_id: str,
    redirect_uri: str,
) -> str:
    code = secrets.token_urlsafe(16)
    created_at = now_iso()
    expires_at = (utc_now() + timedelta(minutes=settings.auth_code_ttl_minutes)).isoformat()
    repository.create_auth_code(
        code=code,
        provider=settings.mock_provider,
        client_id=client_id,
        state=state,
        redirect_uri=redirect_uri,
        account_id=DEFAULT_ACCOUNT.account_id,
        account_name=DEFAULT_ACCOUNT.account_name,
        created_at=created_at,
        expires_at=expires_at,
    )
    return code


def exchange_code_for_token(
    settings: Settings,
    repository: DashboardRepository,
    *,
    code: str,
    state: str,
    redirect_uri: str,
    client_id: str,
) -> dict[str, str]:
    code_row = repository.get_auth_code(code)
    if code_row is None:
        raise HTTPException(status_code=400, detail="Invalid authorization code.")
    if code_row["provider"] != settings.mock_provider:
        raise HTTPException(status_code=400, detail="Authorization code provider mismatch.")
    if code_row["consumed_at"] is not None:
        raise HTTPException(status_code=400, detail="Authorization code has already been used.")
    if is_expired(code_row["expires_at"]):
        raise HTTPException(status_code=400, detail="Authorization code has expired.")
    if code_row["state"] != state:
        raise HTTPException(
            status_code=400,
            detail="Authorization code does not belong to this OAuth state.",
        )
    if code_row["redirect_uri"] != redirect_uri:
        raise HTTPException(status_code=400, detail="Authorization code redirect URI mismatch.")
    if code_row["client_id"] != client_id:
        raise HTTPException(status_code=400, detail="Authorization code client mismatch.")

    issued_at = now_iso()
    expires_at = (utc_now() + timedelta(minutes=settings.access_token_ttl_minutes)).isoformat()
    access_token = f"mock_access_{secrets.token_hex(16)}"
    refresh_token = f"mock_refresh_{secrets.token_hex(16)}"

    repository.mark_auth_code_consumed(code, issued_at)
    repository.create_mock_token(
        access_token=access_token,
        refresh_token=refresh_token,
        account_id=code_row["account_id"],
        account_name=code_row["account_name"],
        created_at=issued_at,
        expires_at=expires_at,
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_at": expires_at,
        "account_id": code_row["account_id"],
        "account_name": code_row["account_name"],
    }


def refresh_access_token(
    settings: Settings,
    repository: DashboardRepository,
    current_refresh_token: str,
) -> dict[str, str]:
    token_row = repository.get_mock_token_by_refresh_token(current_refresh_token)
    if token_row is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token.")

    new_access_token = f"mock_access_{secrets.token_hex(16)}"
    new_refresh_token = f"mock_refresh_{secrets.token_hex(16)}"
    expires_at = (utc_now() + timedelta(minutes=settings.access_token_ttl_minutes)).isoformat()
    repository.rotate_mock_tokens(
        current_refresh_token=current_refresh_token,
        new_access_token=new_access_token,
        new_refresh_token=new_refresh_token,
        expires_at=expires_at,
    )

    return {
        "access_token": new_access_token,
        "refresh_token": new_refresh_token,
        "expires_at": expires_at,
        "account_id": token_row["account_id"],
        "account_name": token_row["account_name"],
    }


def get_profile(repository: DashboardRepository, access_token: str) -> dict[str, str]:
    token_row = repository.get_mock_token_by_access_token(access_token)
    if token_row is None:
        raise HTTPException(status_code=401, detail="Invalid access token.")
    if is_expired(token_row["expires_at"]):
        raise HTTPException(status_code=401, detail="Access token has expired.")

    return {
        "account_id": token_row["account_id"],
        "account_name": token_row["account_name"],
        "plan": "business",
    }


def get_projects(account_id: str) -> list[dict[str, object]]:
    suffix = account_id[-3:]
    return [
        {
            "project_id": f"prj-{suffix}-001",
            "name": "Referral API",
            "status": "active",
            "events_today": 12840,
        },
        {
            "project_id": f"prj-{suffix}-002",
            "name": "Partner Dashboard",
            "status": "active",
            "events_today": 4220,
        },
        {
            "project_id": f"prj-{suffix}-003",
            "name": "Webhook Relay",
            "status": "paused",
            "events_today": 140,
        },
    ]
