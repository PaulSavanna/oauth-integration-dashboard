from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import HTTPException

from backend.config import Settings
from backend.repositories import DashboardRepository
from backend.services import mock_provider
from backend.utils import is_expired, json_loads, now_iso


def serialize_integration(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "provider": row["provider"],
        "account_id": row["account_id"],
        "account_name": row["account_name"],
        "token_expires_at": row["token_expires_at"],
        "connected_at": row["connected_at"],
        "updated_at": row["updated_at"],
        "status": row["status"],
    }


def serialize_log(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "integration_id": row["integration_id"],
        "action": row["action"],
        "status": row["status"],
        "details": json_loads(row["details"]),
        "created_at": row["created_at"],
    }


def serialize_snapshot(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "integration_id": row["integration_id"],
        "snapshot_type": row["snapshot_type"],
        "payload": json_loads(row["payload"]),
        "created_at": row["created_at"],
    }


def serialize_webhook(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "event_type": row["event_type"],
        "external_id": row["external_id"],
        "status": row["status"],
        "payload": json_loads(row["payload"]),
        "received_at": row["received_at"],
    }


def get_dashboard_data(settings: Settings, repository: DashboardRepository) -> dict[str, Any]:
    repository.purge_expired_records(now_iso=now_iso())
    sync_logs = repository.list_sync_logs(limit=settings.sync_log_limit)
    webhooks = repository.list_webhook_events(limit=settings.webhook_limit)
    return {
        "integrations": [serialize_integration(row) for row in repository.list_integrations()],
        "sync_logs": [serialize_log(row) for row in sync_logs],
        "webhooks": [serialize_webhook(row) for row in webhooks],
    }


def complete_oauth_callback(
    settings: Settings,
    repository: DashboardRepository,
    *,
    code: str,
    state: str,
) -> int:
    state_row = mock_provider.validate_oauth_state(repository, state)
    token_response = mock_provider.exchange_code_for_token(
        settings,
        repository,
        code=code,
        state=state,
        redirect_uri=state_row["redirect_uri"],
        client_id=settings.mock_client_id,
    )
    integration_exists = repository.get_integration_by_provider_account(
        provider=settings.mock_provider,
        account_id=token_response["account_id"],
    )

    timestamp = now_iso()
    integration_id = repository.upsert_integration(
        provider=settings.mock_provider,
        account_id=token_response["account_id"],
        account_name=token_response["account_name"],
        access_token=token_response["access_token"],
        refresh_token=token_response["refresh_token"],
        token_expires_at=token_response["expires_at"],
        connected_at=integration_exists["connected_at"] if integration_exists else timestamp,
        updated_at=timestamp,
        status="connected",
    )
    repository.insert_sync_log(
        integration_id=integration_id,
        action="oauth_reconnect" if integration_exists else "oauth_connect",
        status="success",
        details={
            "account_id": token_response["account_id"],
            "account_name": token_response["account_name"],
        },
        created_at=timestamp,
    )
    repository.delete_oauth_state(state)
    return integration_id


def sync_integration(
    settings: Settings,
    repository: DashboardRepository,
    integration_id: int,
) -> dict[str, Any]:
    integration = repository.get_integration_by_id(integration_id)
    if integration is None:
        raise HTTPException(status_code=404, detail="Integration not found.")
    if integration["provider"] != settings.mock_provider:
        raise HTTPException(status_code=422, detail="Unsupported provider.")

    access_token = integration["access_token"]
    refresh_token = integration["refresh_token"]
    token_expires_at = integration["token_expires_at"]
    token_refreshed = False
    timestamp = now_iso()

    try:
        if is_expired(token_expires_at):
            refreshed = mock_provider.refresh_access_token(
                settings,
                repository,
                refresh_token,
            )
            access_token = refreshed["access_token"]
            refresh_token = refreshed["refresh_token"]
            token_expires_at = refreshed["expires_at"]
            token_refreshed = True

        profile = mock_provider.get_profile(repository, access_token)
        projects = mock_provider.get_projects(profile["account_id"])
    except HTTPException as exc:
        repository.update_integration_after_sync(
            integration_id=integration_id,
            account_name=integration["account_name"],
            access_token=access_token,
            refresh_token=refresh_token,
            token_expires_at=token_expires_at,
            updated_at=timestamp,
            status="error",
        )
        repository.insert_sync_log(
            integration_id=integration_id,
            action="manual_sync",
            status="failed",
            details={"error": exc.detail, "token_refreshed": token_refreshed},
            created_at=timestamp,
        )
        raise

    repository.insert_snapshot(
        integration_id=integration_id,
        snapshot_type="projects",
        payload={"profile": profile, "projects": projects},
        created_at=timestamp,
    )
    repository.update_integration_after_sync(
        integration_id=integration_id,
        account_name=profile["account_name"],
        access_token=access_token,
        refresh_token=refresh_token,
        token_expires_at=token_expires_at,
        updated_at=timestamp,
        status="connected",
    )
    repository.insert_sync_log(
        integration_id=integration_id,
        action="manual_sync",
        status="success",
        details={"projects_synced": len(projects), "token_refreshed": token_refreshed},
        created_at=timestamp,
    )

    return {
        "message": "Sync completed.",
        "projects_synced": len(projects),
        "account_name": profile["account_name"],
        "token_refreshed": token_refreshed,
    }


def list_snapshots(
    settings: Settings,
    repository: DashboardRepository,
    integration_id: int,
) -> list[dict[str, Any]]:
    integration = repository.get_integration_by_id(integration_id)
    if integration is None:
        raise HTTPException(status_code=404, detail="Integration not found.")
    rows = repository.list_snapshots(
        integration_id=integration_id,
        limit=settings.snapshot_limit,
    )
    return [serialize_snapshot(row) for row in rows]


def receive_webhook(
    repository: DashboardRepository,
    *,
    event_type: str,
    external_id: str,
    status: str,
    payload: dict[str, Any],
) -> dict[str, str]:
    try:
        repository.insert_webhook_event(
            event_type=event_type,
            external_id=external_id,
            status=status,
            payload=payload,
            received_at=now_iso(),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Duplicate webhook.") from exc
    return {"message": "Webhook accepted.", "external_id": external_id}


def seed_demo_data(settings: Settings, repository: DashboardRepository) -> None:
    if not settings.seed_demo_data:
        return
    if repository.count_integrations() > 0:
        return

    issued_at = now_iso()
    token_expires_at = (
        mock_provider.utc_now() + mock_provider.timedelta(minutes=settings.access_token_ttl_minutes)
    ).isoformat()
    seed_refresh_token = "mock_refresh_seed_001"
    seed_access_token = "mock_access_seed_001"
    repository.create_mock_token(
        access_token=seed_access_token,
        refresh_token=seed_refresh_token,
        account_id=mock_provider.DEFAULT_ACCOUNT.account_id,
        account_name=mock_provider.DEFAULT_ACCOUNT.account_name,
        created_at=issued_at,
        expires_at=token_expires_at,
    )
    integration_id = repository.upsert_integration(
        provider=settings.mock_provider,
        account_id=mock_provider.DEFAULT_ACCOUNT.account_id,
        account_name=mock_provider.DEFAULT_ACCOUNT.account_name,
        access_token=seed_access_token,
        refresh_token=seed_refresh_token,
        token_expires_at=token_expires_at,
        connected_at=issued_at,
        updated_at=issued_at,
        status="connected",
    )
    if not repository.has_snapshot(integration_id=integration_id, snapshot_type="projects"):
        repository.insert_snapshot(
            integration_id=integration_id,
            snapshot_type="projects",
            payload={
                "profile": {
                    "account_id": mock_provider.DEFAULT_ACCOUNT.account_id,
                    "account_name": mock_provider.DEFAULT_ACCOUNT.account_name,
                    "plan": "business",
                },
                "projects": mock_provider.get_projects(
                    mock_provider.DEFAULT_ACCOUNT.account_id,
                ),
            },
            created_at=issued_at,
        )
    repository.insert_sync_log(
        integration_id=integration_id,
        action="seed_data",
        status="success",
        details={"message": "Demo data initialized."},
        created_at=issued_at,
    )
