function getDefaultApiBaseUrl() {
  if (typeof window === "undefined") {
    return "http://localhost:8001/api/v1";
  }

  const { protocol, hostname } = window.location;
  return `${protocol}//${hostname}:8001/api/v1`;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || getDefaultApiBaseUrl();

async function parseResponse(response) {
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const message =
      typeof payload === "string" ? payload : payload.detail || payload.message || "Request failed";
    const error = new Error(message);
    error.status = response.status;
    error.payload = payload;
    throw error;
  }

  return payload;
}

export async function apiRequest(path, options = {}) {
  const { accessToken, body, headers = {}, isFormData = false } = options;
  const requestHeaders = new Headers(headers);

  if (!isFormData) {
    requestHeaders.set("Content-Type", "application/json");
  }
  if (accessToken) {
    requestHeaders.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: options.method || "GET",
    headers: requestHeaders,
    body: body ? (isFormData ? body : JSON.stringify(body)) : undefined,
  });

  return parseResponse(response);
}

export { API_BASE_URL };
