from __future__ import annotations

from html import escape
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from backend.config import Settings
from backend.dependencies import get_repository, get_settings
from backend.repositories import DashboardRepository
from backend.schemas import OAuthStartResponse
from backend.security import require_operator_access
from backend.services import dashboard, mock_provider

router = APIRouter(tags=["oauth"])


def render_mock_provider_page(
    settings: Settings,
    *,
    client_id: str,
    redirect_uri: str,
    scope: str,
    state: str,
) -> HTMLResponse:
    template_path = settings.static_dir / "mock-provider.html"
    content = template_path.read_text(encoding="utf-8")
    replacements = {
        "{{account_name}}": escape(mock_provider.DEFAULT_ACCOUNT.account_name),
        "{{scope}}": escape(scope or "profile"),
        "{{client_id}}": escape(client_id, quote=True),
        "{{redirect_uri}}": escape(redirect_uri, quote=True),
        "{{state}}": escape(state, quote=True),
    }
    for placeholder, value in replacements.items():
        content = content.replace(placeholder, value)
    return HTMLResponse(content=content)


@router.post(
    "/api/oauth/start",
    response_model=OAuthStartResponse,
    dependencies=[Depends(require_operator_access)],
)
def start_oauth_flow(
    request: Request,
    settings: Settings = Depends(get_settings),
    repository: DashboardRepository = Depends(get_repository),
) -> OAuthStartResponse:
    redirect_uri = str(request.url_for("oauth_callback"))
    repository.purge_expired_records(now_iso=mock_provider.now_iso())
    state = mock_provider.create_state(settings, repository, redirect_uri)
    params = {
        "client_id": settings.mock_client_id,
        "redirect_uri": redirect_uri,
        "state": state,
        "scope": "profile projects webhooks",
        "response_type": "code",
    }
    return OAuthStartResponse(authorize_url=f"/mock-provider/authorize?{urlencode(params)}")


@router.get("/oauth/callback", name="oauth_callback")
def oauth_callback(
    code: str,
    state: str,
    settings: Settings = Depends(get_settings),
    repository: DashboardRepository = Depends(get_repository),
) -> RedirectResponse:
    dashboard.complete_oauth_callback(settings, repository, code=code, state=state)
    return RedirectResponse(url="/?connected=1", status_code=302)


@router.get("/mock-provider/authorize")
def mock_authorize(
    client_id: str,
    redirect_uri: str,
    state: str,
    scope: str = "",
    response_type: str = "code",
    settings: Settings = Depends(get_settings),
    repository: DashboardRepository = Depends(get_repository),
) -> HTMLResponse:
    if client_id != settings.mock_client_id:
        raise HTTPException(status_code=400, detail="Unknown client_id.")
    if response_type != "code":
        raise HTTPException(status_code=400, detail="Unsupported response_type.")

    mock_provider.validate_oauth_state(repository, state, redirect_uri=redirect_uri)
    return render_mock_provider_page(
        settings,
        client_id=client_id,
        redirect_uri=redirect_uri,
        scope=scope,
        state=state,
    )


@router.post("/mock-provider/approve")
def mock_approve(
    client_id: str = Form(...),
    redirect_uri: str = Form(...),
    state: str = Form(...),
    settings: Settings = Depends(get_settings),
    repository: DashboardRepository = Depends(get_repository),
) -> RedirectResponse:
    if client_id != settings.mock_client_id:
        raise HTTPException(status_code=400, detail="Unknown client_id.")

    mock_provider.validate_oauth_state(repository, state, redirect_uri=redirect_uri)
    code = mock_provider.create_authorization_code(
        settings,
        repository,
        state=state,
        client_id=client_id,
        redirect_uri=redirect_uri,
    )

    separator = "&" if "?" in redirect_uri else "?"
    return RedirectResponse(
        url=f"{redirect_uri}{separator}code={code}&state={state}",
        status_code=303,
    )
