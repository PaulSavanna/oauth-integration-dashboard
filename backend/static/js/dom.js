export const elements = {
  summary: document.querySelector("#summary"),
  integrationsBody: document.querySelector("#integrations-body"),
  syncBody: document.querySelector("#sync-body"),
  webhooksBody: document.querySelector("#webhooks-body"),
  connectButton: document.querySelector("#connect-button"),
  refreshButton: document.querySelector("#refresh-button"),
  resetButton: document.querySelector("#reset-button"),
  sendWebhookButton: document.querySelector("#send-webhook-button"),
  operatorUsername: document.querySelector("#operator-username"),
  operatorPassword: document.querySelector("#operator-password"),
  operatorStatus: document.querySelector("#operator-status"),
  webhookSecret: document.querySelector("#webhook-secret"),
  webhookStatus: document.querySelector("#webhook-status"),
  webhookPayload: document.querySelector("#webhook-payload"),
  toast: document.querySelector("#toast"),
};

let toastTimerId = null;

export function updateCredentialIndicators() {
  const hasOperatorCredentials = Boolean(
    elements.operatorUsername.value && elements.operatorPassword.value,
  );
  elements.operatorStatus.textContent = hasOperatorCredentials
    ? "Configured"
    : "Not configured";
  elements.operatorStatus.className = hasOperatorCredentials
    ? "pill pill-success"
    : "pill pill-neutral";

  const hasWebhookSecret = Boolean(elements.webhookSecret.value);
  elements.webhookStatus.textContent = hasWebhookSecret
    ? "Secret configured"
    : "Signature required";
  elements.webhookStatus.className = hasWebhookSecret
    ? "pill pill-success"
    : "pill pill-neutral";
}

export function clearElement(node) {
  while (node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

export function createElement(tagName, className, textContent) {
  const element = document.createElement(tagName);
  if (className) {
    element.className = className;
  }
  if (textContent !== undefined) {
    element.textContent = textContent;
  }
  return element;
}

export function appendCell(row, content) {
  const cell = document.createElement("td");
  if (content instanceof Node) {
    cell.append(content);
  } else {
    cell.textContent = String(content);
  }
  row.append(cell);
}

export function createEmptyRow(columnCount, message) {
  const row = document.createElement("tr");
  const cell = createElement("td", "empty-state", message);
  cell.colSpan = columnCount;
  row.append(cell);
  return row;
}

export function formatDateTime(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export function formatJson(value) {
  return JSON.stringify(value, null, 2);
}

export function buildStatusPill(text) {
  const normalized = String(text).toLowerCase();
  let className = "pill pill-neutral";

  if (["connected", "success", "received", "configured"].includes(normalized)) {
    className = "pill pill-success";
  } else if (["failed", "error", "expired"].includes(normalized)) {
    className = "pill pill-danger";
  }

  return createElement("span", className, text);
}

export function showToast(message, variant = "success") {
  elements.toast.textContent = message;
  elements.toast.hidden = false;
  elements.toast.className = `toast toast-${variant}`;

  window.clearTimeout(toastTimerId);
  toastTimerId = window.setTimeout(() => {
    elements.toast.hidden = true;
  }, 3200);
}

export function setGlobalLoading(isLoading) {
  elements.connectButton.disabled = isLoading;
  elements.refreshButton.disabled = isLoading;
  elements.resetButton.disabled = isLoading;
  elements.sendWebhookButton.disabled = isLoading;
}
