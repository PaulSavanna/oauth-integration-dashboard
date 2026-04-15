from __future__ import annotations

from urllib.parse import parse_qs, urlparse


def test_healthcheck(client) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_starts_empty(client) -> None:
    response = client.get("/api/integrations")

    payload = response.json()
    assert response.status_code == 200
    assert payload["integrations"] == []
    assert payload["sync_logs"] == []
    assert payload["webhooks"] == []


def test_sync_endpoint_requires_operator_credentials(client) -> None:
    response = client.post("/api/integrations/1/sync")

    assert response.status_code == 401


def test_sync_endpoint(client, operator_headers) -> None:
    start_response = client.post("/api/oauth/start", headers=operator_headers)
    authorize_url = start_response.json()["authorize_url"]
    query = parse_qs(urlparse(authorize_url).query)

    approve_response = client.post(
        "/mock-provider/approve",
        data={
            "client_id": query["client_id"][0],
            "redirect_uri": query["redirect_uri"][0],
            "state": query["state"][0],
        },
        follow_redirects=False,
    )
    client.get(approve_response.headers["location"], follow_redirects=False)

    integrations = client.get("/api/integrations").json()["integrations"]
    integration_id = integrations[0]["id"]
    response = client.post(f"/api/integrations/{integration_id}/sync", headers=operator_headers)

    assert response.status_code == 200
    assert response.json()["projects_synced"] == 3


def test_webhook_requires_signature(client, webhook_payload_text) -> None:
    response = client.post(
        "/api/webhooks/mock-service",
        content=webhook_payload_text,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 401


def test_webhook_duplicate_detection(client, webhook_payload_text, webhook_headers) -> None:
    first_response = client.post(
        "/api/webhooks/mock-service",
        content=webhook_payload_text,
        headers=webhook_headers,
    )
    second_response = client.post(
        "/api/webhooks/mock-service",
        content=webhook_payload_text,
        headers=webhook_headers,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 409


def test_oauth_connect_flow(client, operator_headers) -> None:
    start_response = client.post("/api/oauth/start", headers=operator_headers)
    assert start_response.status_code == 200

    authorize_url = start_response.json()["authorize_url"]
    authorize_page = client.get(authorize_url)
    assert authorize_page.status_code == 200

    query = parse_qs(urlparse(authorize_url).query)
    state = query["state"][0]
    redirect_uri = query["redirect_uri"][0]
    client_id = query["client_id"][0]

    approve_response = client.post(
        "/mock-provider/approve",
        data={"client_id": client_id, "redirect_uri": redirect_uri, "state": state},
        follow_redirects=False,
    )
    assert approve_response.status_code == 303

    callback_response = client.get(approve_response.headers["location"], follow_redirects=False)
    assert callback_response.status_code == 302
    assert callback_response.headers["location"] == "/?connected=1"


def test_oauth_rejects_state_code_mixup(client, operator_headers) -> None:
    start_one = client.post("/api/oauth/start", headers=operator_headers).json()["authorize_url"]
    start_two = client.post("/api/oauth/start", headers=operator_headers).json()["authorize_url"]

    query_one = parse_qs(urlparse(start_one).query)
    query_two = parse_qs(urlparse(start_two).query)

    approve_response = client.post(
        "/mock-provider/approve",
        data={
            "client_id": query_one["client_id"][0],
            "redirect_uri": query_one["redirect_uri"][0],
            "state": query_one["state"][0],
        },
        follow_redirects=False,
    )
    callback_query = parse_qs(urlparse(approve_response.headers["location"]).query)
    code = callback_query["code"][0]

    mixed_callback = client.get(
        "/oauth/callback",
        params={"code": code, "state": query_two["state"][0]},
        follow_redirects=False,
    )

    assert mixed_callback.status_code == 400


def test_demo_reset_requires_operator_credentials(client) -> None:
    response = client.post("/api/demo/reset")

    assert response.status_code == 401


def test_demo_reset_clears_state(
    client, operator_headers, webhook_payload_text, webhook_headers
) -> None:
    start_response = client.post("/api/oauth/start", headers=operator_headers)
    authorize_url = start_response.json()["authorize_url"]
    query = parse_qs(urlparse(authorize_url).query)
    approve_response = client.post(
        "/mock-provider/approve",
        data={
            "client_id": query["client_id"][0],
            "redirect_uri": query["redirect_uri"][0],
            "state": query["state"][0],
        },
        follow_redirects=False,
    )
    client.get(approve_response.headers["location"], follow_redirects=False)
    client.post(
        "/api/webhooks/mock-service",
        content=webhook_payload_text,
        headers=webhook_headers,
    )

    reset_response = client.post("/api/demo/reset", headers=operator_headers)
    dashboard_response = client.get("/api/integrations")

    assert reset_response.status_code == 200
    assert reset_response.json()["message"] == "Demo state cleared."
    assert dashboard_response.json()["integrations"] == []
    assert dashboard_response.json()["webhooks"] == []
