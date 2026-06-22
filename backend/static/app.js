import {
  elements,
  setGlobalLoading,
  showToast,
  updateCredentialIndicators,
} from "/static/js/dom.js";
import {
  applyConfig,
  renderIntegrations,
  renderSummary,
  renderSyncLogs,
  renderWebhooks,
  updateSyncButtons,
} from "/static/js/render.js";

const syncRequestState = new Set();
let appConfig = null;

function readOperatorAuthorizationHeader() {
  const username = elements.operatorUsername.value.trim();
  const password = elements.operatorPassword.value;
  if (!username || !password) {
    throw new Error("Enter operator credentials first.");
  }
  const encoded = window.btoa(`${username}:${password}`);
  return `Basic ${encoded}`;
}

async function apiRequest(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      ...(options.headers ?? {}),
    },
    ...options,
  });

  const contentType = response.headers.get("content-type") ?? "";
  const isJson = contentType.includes("application/json");
  const body = isJson ? await response.json() : await response.text();

  if (!response.ok) {
    const detail = typeof body === "object" && body !== null ? body.detail : body;
    throw new Error(detail || `Request failed with status ${response.status}.`);
  }

  return body;
}

async function loadDashboard() {
  setGlobalLoading(true);
  try {
    const data = await apiRequest("/api/integrations");
    renderSummary(data);
    renderIntegrations(data.integrations, (integrationId) => {
      void syncIntegration(integrationId);
    });
    renderSyncLogs(data.sync_logs);
    renderWebhooks(data.webhooks);
    updateSyncButtons(syncRequestState);
  } finally {
    setGlobalLoading(false);
  }
}

async function syncIntegration(integrationId) {
  syncRequestState.add(integrationId);
  updateSyncButtons(syncRequestState);

  try {
    const result = await apiRequest(`/api/integrations/${integrationId}/sync`, {
      method: "POST",
      headers: { Authorization: readOperatorAuthorizationHeader() },
    });
    const suffix = result.token_refreshed
      ? " Token was refreshed automatically."
      : "";
    showToast(
      `${result.message} ${result.projects_synced} projects synced.${suffix}`.trim(),
      "success",
    );
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    syncRequestState.delete(integrationId);
    updateSyncButtons(syncRequestState);
    await loadDashboard();
  }
}

async function createWebhookSignature(payloadText, secret) {
  const encoder = new TextEncoder();
  const key = await window.crypto.subtle.importKey(
    "raw",
    encoder.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = await window.crypto.subtle.sign("HMAC", key, encoder.encode(payloadText));
  const bytes = Array.from(new Uint8Array(signature));
  const hex = bytes.map((byte) => byte.toString(16).padStart(2, "0")).join("");
  return `sha256=${hex}`;
}

async function sendWebhook() {
  try {
    const payloadText = elements.webhookPayload.value.trim();
    JSON.parse(payloadText);
    const secret = elements.webhookSecret.value.trim();
    if (!secret) {
      throw new Error("Enter the webhook secret first.");
    }

    const signature = await createWebhookSignature(payloadText, secret);
    const result = await apiRequest("/api/webhooks/mock-service", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-MockHub-Signature": signature,
      },
      body: payloadText,
    });
    await loadDashboard();
    showToast(`${result.message} External ID: ${result.external_id}.`, "success");
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function resetDemo() {
  if (appConfig && !appConfig.demo_reset_enabled) {
    showToast("Demo reset is disabled in server configuration.", "error");
    return;
  }

  try {
    const result = await apiRequest("/api/demo/reset", {
      method: "POST",
      headers: { Authorization: readOperatorAuthorizationHeader() },
    });
    await loadDashboard();
    showToast(result.message, "success");
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function startOauth() {
  try {
    const result = await apiRequest("/api/oauth/start", {
      method: "POST",
      headers: { Authorization: readOperatorAuthorizationHeader() },
    });
    window.location.assign(result.authorize_url);
  } catch (error) {
    showToast(error.message, "error");
  }
}

function attachEventListeners() {
  elements.connectButton.addEventListener("click", () => {
    void startOauth();
  });
  elements.refreshButton.addEventListener("click", () => {
    void loadDashboard().catch((error) => showToast(error.message, "error"));
  });
  elements.resetButton.addEventListener("click", () => {
    void resetDemo().catch((error) => showToast(error.message, "error"));
  });
  elements.sendWebhookButton.addEventListener("click", () => {
    void sendWebhook().catch((error) => showToast(error.message, "error"));
  });
  for (const input of [
    elements.operatorUsername,
    elements.operatorPassword,
    elements.webhookSecret,
  ]) {
    input.addEventListener("input", updateCredentialIndicators);
  }
}

function maybeShowConnectedMessage() {
  const url = new URL(window.location.href);
  if (url.searchParams.get("connected") === "1") {
    const provider = appConfig?.provider ?? "provider";
    showToast(`${provider} connected successfully.`, "success");
    url.searchParams.delete("connected");
    window.history.replaceState({}, document.title, url.pathname + url.search);
  }
}

async function init() {
  updateCredentialIndicators();
  attachEventListeners();
  try {
    const config = await apiRequest("/api/config");
    appConfig = config;
    applyConfig(config);
    maybeShowConnectedMessage();
    await loadDashboard();
  } catch (error) {
    showToast(error.message, "error");
  }
}

void init();
