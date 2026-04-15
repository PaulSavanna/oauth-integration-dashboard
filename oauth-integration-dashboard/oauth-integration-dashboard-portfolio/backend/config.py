from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent


def _load_local_dotenv(base_dir: Path) -> None:
    dotenv_path = base_dir / ".env"
    if not dotenv_path.exists():
        return

    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def _env_flag(name: str, default: bool) -> bool:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    base_dir: Path
    data_dir: Path
    static_dir: Path
    db_path: Path
    app_title: str
    app_version: str
    mock_client_id: str
    mock_provider: str
    oauth_state_ttl_minutes: int
    auth_code_ttl_minutes: int
    access_token_ttl_minutes: int
    sync_log_limit: int
    webhook_limit: int
    snapshot_limit: int
    max_webhook_body_bytes: int
    operator_username: str
    operator_password: str
    webhook_signing_secret: str
    allow_demo_reset: bool
    seed_demo_data: bool


def build_settings(base_dir: Path | None = None, db_path: Path | None = None) -> Settings:
    resolved_base_dir = (base_dir or Path.cwd()).resolve()
    _load_local_dotenv(resolved_base_dir)

    resolved_data_dir = resolved_base_dir / "data"
    resolved_static_dir = PACKAGE_DIR / "static"

    env_db_path = os.getenv("OAUTH_DASHBOARD_DB_PATH")
    if db_path is not None:
        resolved_db_path = db_path.resolve()
    elif env_db_path is not None:
        candidate = Path(env_db_path)
        if candidate.is_absolute():
            resolved_db_path = candidate
        else:
            resolved_db_path = (resolved_base_dir / candidate).resolve()
    else:
        resolved_db_path = (resolved_data_dir / "integrations.db").resolve()

    return Settings(
        base_dir=resolved_base_dir,
        data_dir=resolved_data_dir,
        static_dir=resolved_static_dir,
        db_path=resolved_db_path,
        app_title="OAuth Integration Dashboard",
        app_version="3.2.0",
        mock_client_id="portfolio-demo-client",
        mock_provider="mockhub",
        oauth_state_ttl_minutes=10,
        auth_code_ttl_minutes=5,
        access_token_ttl_minutes=60,
        sync_log_limit=20,
        webhook_limit=20,
        snapshot_limit=20,
        max_webhook_body_bytes=32_768,
        operator_username=os.getenv(
            "OAUTH_DASHBOARD_OPERATOR_USERNAME",
            "demo-operator",
        ),
        operator_password=os.getenv(
            "OAUTH_DASHBOARD_OPERATOR_PASSWORD",
            "change-me-before-deploy",
        ),
        webhook_signing_secret=os.getenv(
            "OAUTH_DASHBOARD_WEBHOOK_SECRET",
            "change-me-before-deploy",
        ),
        allow_demo_reset=_env_flag("OAUTH_DASHBOARD_ALLOW_DEMO_RESET", True),
        seed_demo_data=_env_flag("OAUTH_DASHBOARD_SEED_DEMO_DATA", False),
    )
