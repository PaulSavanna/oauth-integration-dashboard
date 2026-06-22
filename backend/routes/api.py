from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.config import Settings
from backend.db import db_session, reset_database
from backend.dependencies import get_repository, get_settings
from backend.repositories import DashboardRepository
from backend.schemas import (
    AppConfigResponse,
    DashboardResponse,
    HealthResponse,
    OperationResponse,
    SnapshotRecord,
    SyncResponse,
    WebhookAcceptedResponse,
    WebhookPayloadIn,
)
from backend.security import require_operator_access, require_webhook_signature
from backend.services import dashboard
from backend.utils import utc_now

router = APIRouter(prefix="/api", tags=["api"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", time=utc_now())


@router.get("/config", response_model=AppConfigResponse)
def get_public_config(
    settings: Settings = Depends(get_settings),
) -> AppConfigResponse:
    return AppConfigResponse(
        operator_auth_required=True,
        webhook_signature_required=True,
        demo_reset_enabled=settings.allow_demo_reset,
        provider=settings.mock_provider,
    )


@router.get("/integrations", response_model=DashboardResponse)
def get_integrations(
    settings: Settings = Depends(get_settings),
    repository: DashboardRepository = Depends(get_repository),
) -> DashboardResponse:
    payload = dashboard.get_dashboard_data(settings, repository)
    return DashboardResponse(**payload)


@router.post(
    "/integrations/{integration_id}/sync",
    response_model=SyncResponse,
    dependencies=[Depends(require_operator_access)],
)
def run_sync(
    integration_id: int,
    settings: Settings = Depends(get_settings),
    repository: DashboardRepository = Depends(get_repository),
) -> SyncResponse:
    payload = dashboard.sync_integration(settings, repository, integration_id)
    return SyncResponse(**payload)


@router.get("/integrations/{integration_id}/snapshots", response_model=list[SnapshotRecord])
def get_snapshots(
    integration_id: int,
    settings: Settings = Depends(get_settings),
    repository: DashboardRepository = Depends(get_repository),
) -> list[SnapshotRecord]:
    payload = dashboard.list_snapshots(settings, repository, integration_id)
    return [SnapshotRecord(**item) for item in payload]


@router.post(
    "/webhooks/mock-service",
    response_model=WebhookAcceptedResponse,
    dependencies=[Depends(require_webhook_signature)],
)
def receive_webhook(
    payload: WebhookPayloadIn,
    repository: DashboardRepository = Depends(get_repository),
) -> WebhookAcceptedResponse:
    result = dashboard.receive_webhook(
        repository,
        event_type=payload.event_type,
        external_id=payload.external_id,
        status=payload.status,
        payload=payload.payload,
    )
    return WebhookAcceptedResponse(**result)


@router.post(
    "/demo/reset",
    response_model=OperationResponse,
    dependencies=[Depends(require_operator_access)],
)
def reset_demo(settings: Settings = Depends(get_settings)) -> OperationResponse:
    if not settings.allow_demo_reset:
        raise HTTPException(status_code=403, detail="Demo reset is disabled.")

    reset_database(settings)
    with db_session(settings) as connection:
        dashboard.seed_demo_data(settings, DashboardRepository(connection))

    message = "Demo restored." if settings.seed_demo_data else "Demo state cleared."
    return OperationResponse(message=message)
