from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.config import Settings, build_settings
from backend.db import db_session, initialize_database
from backend.repositories import DashboardRepository
from backend.routes import api, frontend, oauth
from backend.services import dashboard


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or build_settings()
    resolved_settings.data_dir.mkdir(parents=True, exist_ok=True)
    resolved_settings.static_dir.mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        initialize_database(resolved_settings)
        with db_session(resolved_settings) as connection:
            dashboard.seed_demo_data(
                resolved_settings,
                DashboardRepository(connection),
            )
        yield

    app = FastAPI(
        title=resolved_settings.app_title,
        version=resolved_settings.app_version,
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings

    app.include_router(frontend.router)
    app.include_router(api.router)
    app.include_router(oauth.router)
    app.mount("/static", StaticFiles(directory=resolved_settings.static_dir), name="static")
    return app


app = create_app()
