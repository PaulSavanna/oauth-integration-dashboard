from __future__ import annotations

import sqlite3
from typing import Any

from backend.utils import json_dumps


class DashboardRepository:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def purge_expired_records(self, *, now_iso: str) -> None:
        self.connection.execute("DELETE FROM oauth_states WHERE expires_at <= ?", (now_iso,))
        self.connection.execute(
            "DELETE FROM auth_codes WHERE expires_at <= ? OR consumed_at IS NOT NULL",
            (now_iso,),
        )

    def create_oauth_state(
        self,
        *,
        state: str,
        redirect_uri: str,
        created_at: str,
        expires_at: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO oauth_states (state, redirect_uri, created_at, expires_at)
            VALUES (?, ?, ?, ?)
            """,
            (state, redirect_uri, created_at, expires_at),
        )

    def get_oauth_state(self, state: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM oauth_states WHERE state = ?",
            (state,),
        ).fetchone()

    def delete_oauth_state(self, state: str) -> None:
        self.connection.execute("DELETE FROM oauth_states WHERE state = ?", (state,))

    def create_auth_code(
        self,
        *,
        code: str,
        provider: str,
        client_id: str,
        state: str,
        redirect_uri: str,
        account_id: str,
        account_name: str,
        created_at: str,
        expires_at: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO auth_codes (
                code, provider, client_id, state, redirect_uri,
                account_id, account_name, created_at, expires_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                code,
                provider,
                client_id,
                state,
                redirect_uri,
                account_id,
                account_name,
                created_at,
                expires_at,
            ),
        )

    def get_auth_code(self, code: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM auth_codes WHERE code = ?",
            (code,),
        ).fetchone()

    def mark_auth_code_consumed(self, code: str, consumed_at: str) -> None:
        self.connection.execute(
            "UPDATE auth_codes SET consumed_at = ? WHERE code = ?",
            (consumed_at, code),
        )

    def create_mock_token(
        self,
        *,
        access_token: str,
        refresh_token: str,
        account_id: str,
        account_name: str,
        created_at: str,
        expires_at: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO mock_tokens (
                access_token, refresh_token, account_id, account_name, created_at, expires_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                access_token,
                refresh_token,
                account_id,
                account_name,
                created_at,
                expires_at,
            ),
        )

    def get_mock_token_by_access_token(self, access_token: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM mock_tokens WHERE access_token = ?",
            (access_token,),
        ).fetchone()

    def get_mock_token_by_refresh_token(self, refresh_token: str) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM mock_tokens WHERE refresh_token = ?",
            (refresh_token,),
        ).fetchone()

    def rotate_mock_tokens(
        self,
        *,
        current_refresh_token: str,
        new_access_token: str,
        new_refresh_token: str,
        expires_at: str,
    ) -> None:
        self.connection.execute(
            """
            UPDATE mock_tokens
            SET access_token = ?, refresh_token = ?, expires_at = ?
            WHERE refresh_token = ?
            """,
            (new_access_token, new_refresh_token, expires_at, current_refresh_token),
        )

    def get_integration_by_id(self, integration_id: int) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM integrations WHERE id = ?",
            (integration_id,),
        ).fetchone()

    def get_integration_by_provider_account(
        self,
        *,
        provider: str,
        account_id: str,
    ) -> sqlite3.Row | None:
        return self.connection.execute(
            "SELECT * FROM integrations WHERE provider = ? AND account_id = ?",
            (provider, account_id),
        ).fetchone()

    def upsert_integration(
        self,
        *,
        provider: str,
        account_id: str,
        account_name: str,
        access_token: str,
        refresh_token: str,
        token_expires_at: str,
        connected_at: str,
        updated_at: str,
        status: str,
    ) -> int:
        self.connection.execute(
            """
            INSERT INTO integrations (
                provider, account_id, account_name, access_token, refresh_token,
                token_expires_at, connected_at, updated_at, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(provider, account_id) DO UPDATE SET
                account_name = excluded.account_name,
                access_token = excluded.access_token,
                refresh_token = excluded.refresh_token,
                token_expires_at = excluded.token_expires_at,
                updated_at = excluded.updated_at,
                status = excluded.status
            """,
            (
                provider,
                account_id,
                account_name,
                access_token,
                refresh_token,
                token_expires_at,
                connected_at,
                updated_at,
                status,
            ),
        )
        row = self.get_integration_by_provider_account(provider=provider, account_id=account_id)
        if row is None:
            raise RuntimeError("Failed to upsert integration.")
        return int(row["id"])

    def update_integration_after_sync(
        self,
        *,
        integration_id: int,
        account_name: str,
        access_token: str,
        refresh_token: str,
        token_expires_at: str,
        updated_at: str,
        status: str,
    ) -> None:
        self.connection.execute(
            """
            UPDATE integrations
            SET
                account_name = ?,
                access_token = ?,
                refresh_token = ?,
                token_expires_at = ?,
                updated_at = ?,
                status = ?
            WHERE id = ?
            """,
            (
                account_name,
                access_token,
                refresh_token,
                token_expires_at,
                updated_at,
                status,
                integration_id,
            ),
        )

    def list_integrations(self) -> list[sqlite3.Row]:
        return self.connection.execute(
            """
            SELECT
                id,
                provider,
                account_id,
                account_name,
                token_expires_at,
                connected_at,
                updated_at,
                status
            FROM integrations
            ORDER BY connected_at DESC, id DESC
            """
        ).fetchall()

    def insert_sync_log(
        self,
        *,
        integration_id: int,
        action: str,
        status: str,
        details: dict[str, Any],
        created_at: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO sync_logs (integration_id, action, status, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (integration_id, action, status, json_dumps(details), created_at),
        )

    def list_sync_logs(self, *, limit: int) -> list[sqlite3.Row]:
        return self.connection.execute(
            "SELECT * FROM sync_logs ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()

    def insert_snapshot(
        self,
        *,
        integration_id: int,
        snapshot_type: str,
        payload: dict[str, Any],
        created_at: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO sync_snapshots (integration_id, snapshot_type, payload, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (integration_id, snapshot_type, json_dumps(payload), created_at),
        )

    def list_snapshots(self, *, integration_id: int, limit: int) -> list[sqlite3.Row]:
        return self.connection.execute(
            """
            SELECT id, integration_id, snapshot_type, payload, created_at
            FROM sync_snapshots
            WHERE integration_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (integration_id, limit),
        ).fetchall()

    def has_snapshot(self, *, integration_id: int, snapshot_type: str) -> bool:
        row = self.connection.execute(
            "SELECT 1 FROM sync_snapshots WHERE integration_id = ? AND snapshot_type = ? LIMIT 1",
            (integration_id, snapshot_type),
        ).fetchone()
        return row is not None

    def insert_webhook_event(
        self,
        *,
        event_type: str,
        external_id: str,
        status: str,
        payload: dict[str, Any],
        received_at: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO webhook_events (event_type, external_id, status, payload, received_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (event_type, external_id, status, json_dumps(payload), received_at),
        )

    def list_webhook_events(self, *, limit: int) -> list[sqlite3.Row]:
        return self.connection.execute(
            "SELECT * FROM webhook_events ORDER BY received_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()

    def count_integrations(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS total FROM integrations").fetchone()
        return int(row["total"])
