from __future__ import annotations

import hashlib
import hmac
import secrets

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from backend.config import Settings

basic_auth = HTTPBasic(auto_error=False)
WEBHOOK_SIGNATURE_HEADER = "x-mockhub-signature"


def _get_settings(request: Request) -> Settings:
    return request.app.state.settings


def require_operator_access(
    request: Request,
    credentials: HTTPBasicCredentials | None = Depends(basic_auth),
) -> None:
    settings = _get_settings(request)
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Operator credentials are required.",
        headers={"WWW-Authenticate": "Basic realm=oauth-dashboard-operator"},
    )

    if credentials is None:
        raise unauthorized

    is_valid_username = secrets.compare_digest(
        credentials.username,
        settings.operator_username,
    )
    is_valid_password = secrets.compare_digest(
        credentials.password,
        settings.operator_password,
    )
    if not (is_valid_username and is_valid_password):
        raise unauthorized


def build_webhook_signature(body: bytes, secret_key: str) -> str:
    digest = hmac.new(secret_key.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


async def require_webhook_signature(request: Request) -> None:
    settings = _get_settings(request)
    body = await request.body()

    if len(body) > settings.max_webhook_body_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Webhook payload is too large.",
        )

    received_signature = request.headers.get(WEBHOOK_SIGNATURE_HEADER)
    expected_signature = build_webhook_signature(body, settings.webhook_signing_secret)
    if received_signature is None or not secrets.compare_digest(
        received_signature,
        expected_signature,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature.",
        )
