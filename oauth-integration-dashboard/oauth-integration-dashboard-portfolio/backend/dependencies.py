from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Request

from backend.config import Settings
from backend.db import db_session
from backend.repositories import DashboardRepository


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_repository(
    settings: Settings = Depends(get_settings),
) -> Iterator[DashboardRepository]:
    with db_session(settings) as connection:
        yield DashboardRepository(connection)
