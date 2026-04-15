from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: Literal["ok"]
    time: datetime


class AppConfigResponse(BaseModel):
    operator_auth_required: bool
    webhook_signature_required: bool
    demo_reset_enabled: bool
    provider: str


class OAuthStartResponse(BaseModel):
    authorize_url: str


class OperationResponse(BaseModel):
    message: str


class SyncResponse(OperationResponse):
    projects_synced: int
    account_name: str
    token_refreshed: bool


class WebhookAcceptedResponse(OperationResponse):
    external_id: str


class WebhookPayloadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: str = Field(min_length=1, max_length=100)
    external_id: str = Field(min_length=1, max_length=100)
    status: str = Field(default="received", min_length=1, max_length=50)
    payload: dict[str, Any] = Field(default_factory=dict)


class IntegrationRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    provider: str
    account_id: str
    account_name: str
    token_expires_at: datetime
    connected_at: datetime
    updated_at: datetime
    status: str


class SyncLogRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    integration_id: int
    action: str
    status: str
    details: dict[str, Any]
    created_at: datetime


class SnapshotRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    integration_id: int
    snapshot_type: str
    payload: dict[str, Any]
    created_at: datetime


class WebhookEventRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int
    event_type: str
    external_id: str
    status: str
    payload: dict[str, Any]
    received_at: datetime


class DashboardResponse(BaseModel):
    integrations: list[IntegrationRecord]
    sync_logs: list[SyncLogRecord]
    webhooks: list[WebhookEventRecord]
