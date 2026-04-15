from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings, build_settings
from backend.main import create_app


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return build_settings(base_dir=tmp_path, db_path=tmp_path / "test.db")


@pytest.fixture()
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def build_basic_auth_header(username: str, password: str) -> dict[str, str]:
    token = base64.b64encode(f"{username}:{password}".encode()).decode("ascii")
    return {"Authorization": f"Basic {token}"}


@pytest.fixture()
def operator_headers(settings: Settings) -> dict[str, str]:
    return build_basic_auth_header(settings.operator_username, settings.operator_password)


@pytest.fixture()
def webhook_payload_text() -> str:
    payload = {
        "event_type": "integration.sync.completed",
        "external_id": "custom-hook-001",
        "status": "received",
        "payload": {"items": 1},
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


@pytest.fixture()
def webhook_headers(settings: Settings, webhook_payload_text: str) -> dict[str, str]:
    signature = hmac.new(
        settings.webhook_signing_secret.encode("utf-8"),
        webhook_payload_text.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return {
        "Content-Type": "application/json",
        "X-MockHub-Signature": f"sha256={signature}",
    }
