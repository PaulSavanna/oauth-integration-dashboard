import {
  appendCell,
  buildStatusPill,
  clearElement,
  createElement,
  createEmptyRow,
  elements,
  formatDateTime,
  formatJson,
} from "./dom.js";

export function applyConfig(config) {
  elements.resetButton.disabled = !config.demo_reset_enabled;
  if (!config.demo_reset_enabled) {
    elements.resetButton.title = "Demo reset is disabled in server configuration.";
  }
}

export function renderSummary(data) {
  clearElement(elements.summary);

  const items = [
    ["Connected integrations", data.integrations.length],
    ["Sync logs", data.sync_logs.length],
    ["Webhook events", data.webhooks.length],
  ];

  for (const [label, value] of items) {
    const card = createElement("article", "metric card");
    card.append(
      createElement("p", "metric-label", label),
      createElement("p", "metric-value", String(value)),
    );
    elements.summary.append(card);
  }
}

export function updateSyncButtons(syncRequestState) {
  for (const button of document.querySelectorAll("[data-sync-button]")) {
    const integrationId = Number(button.dataset.integrationId);
    const isPending = syncRequestState.has(integrationId);
    button.disabled = isPending;
    button.textContent = isPending ? "Syncing..." : "Run sync";
  }
}

export function renderIntegrations(integrations, onSync) {
  clearElement(elements.integrationsBody);

  if (integrations.length === 0) {
    elements.integrationsBody.append(
      createEmptyRow(6, "No integrations connected yet."),
    );
    return;
  }

  for (const integration of integrations) {
    const row = document.createElement("tr");
    appendCell(row, integration.id);
    appendCell(row, integration.provider);

    const accountCell = document.createElement("td");
    accountCell.append(
      createElement("div", null, integration.account_name),
      createElement("div", "muted", integration.account_id),
    );
    row.append(accountCell);

    appendCell(row, buildStatusPill(integration.status));
    appendCell(row, formatDateTime(integration.token_expires_at));

    const actionCell = document.createElement("td");
    const syncButton = createElement("button", "button button-secondary", "Run sync");
    syncButton.type = "button";
    syncButton.dataset.syncButton = "true";
    syncButton.dataset.integrationId = String(integration.id);
    syncButton.addEventListener("click", () => {
      onSync(integration.id);
    });
    actionCell.append(syncButton);
    row.append(actionCell);

    elements.integrationsBody.append(row);
  }
}

export function renderSyncLogs(syncLogs) {
  clearElement(elements.syncBody);

  if (syncLogs.length === 0) {
    elements.syncBody.append(createEmptyRow(4, "No sync logs recorded yet."));
    return;
  }

  for (const item of syncLogs) {
    const row = document.createElement("tr");
    appendCell(row, formatDateTime(item.created_at));
    appendCell(row, item.action);
    appendCell(row, buildStatusPill(item.status));

    const detailCell = document.createElement("td");
    detailCell.append(createElement("code", "code-block", formatJson(item.details)));
    row.append(detailCell);
    elements.syncBody.append(row);
  }
}

export function renderWebhooks(webhooks) {
  clearElement(elements.webhooksBody);

  if (webhooks.length === 0) {
    elements.webhooksBody.append(createEmptyRow(4, "No webhook events recorded yet."));
    return;
  }

  for (const item of webhooks) {
    const row = document.createElement("tr");
    appendCell(row, formatDateTime(item.received_at));
    appendCell(row, item.event_type);
    appendCell(row, item.external_id);
    appendCell(row, buildStatusPill(item.status));
    elements.webhooksBody.append(row);
  }
}
