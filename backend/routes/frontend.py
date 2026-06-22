from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from backend.config import Settings
from backend.dependencies import get_settings

router = APIRouter()


@router.get("/", include_in_schema=False)
def index(settings: Settings = Depends(get_settings)) -> FileResponse:
    return FileResponse(settings.static_dir / "index.html")
