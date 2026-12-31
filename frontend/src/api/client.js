/**
 * Thin fetch wrapper around the EatGood FastAPI backend.
 *
 * - Automatically attaches the Bearer JWT from localStorage if present.
 * - Converts FastAPI JSON errors (including Pydantic validation errors) into
 *   friendly Error messages the UI can show directly.
 */

// Read backend API URL strictly from Vite env var (no hardcoded localhost URL).
// Set VITE_API_URL in frontend/.env locally and in Vercel Project Settings in production.
const API_BASE = (import.meta.env.VITE_API_URL || "").trim().replace(/\/$/, "");

function getApiBase() {
  if (!API_BASE) {
    throw new Error(
      "VITE_API_URL is not configured. Set it in frontend/.env (local) or Vercel Environment Variables (production)."
    );
  }
  return API_BASE;
}

export const TOKEN_KEY = "eatgood_token";
export const SESSION_EXPIRED_MESSAGE = "Your session expired. Please sign in again.";

let unauthorizedHandler = null;

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler;
}

function handleUnauthorized() {
  setStoredToken(null);
  if (unauthorizedHandler) {
    unauthorizedHandler(SESSION_EXPIRED_MESSAGE);
  }
}

export function getStoredToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

function formatErrorMessage(data, fallback) {
  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail) && data.detail.length > 0) {
    // FastAPI validation error list -> show first readable message
    const first = data.detail[0];
    const field = first.loc ? first.loc[first.loc.length - 1] : "";
    return field ? `${field}: ${first.msg}` : first.msg;
  }
  return fallback;
}

export async function apiFetch(path, { method = "GET", body, token } = {}) {
  const authToken = token !== undefined ? token : getStoredToken();
  const headers = { "Content-Type": "application/json" };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }

  let response;
  try {
    response = await fetch(`${getApiBase()}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error(
      "Cannot reach the EatGood API server. Please check your connection and try again."
    );
  }

  const isJson = (response.headers.get("content-type") || "").includes(
    "application/json"
  );
  const data = isJson ? await response.json() : null;

  if (!response.ok) {
    if (response.status === 401 && authToken) {
      handleUnauthorized();
    }
    const message = formatErrorMessage(
      data,
      `Request failed with status ${response.status}.`
    );
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return data;
}

/**
 * Fetch a binary file (such as the downloadable FSSAI PDF report) with Bearer auth.
 */
export async function apiFetchBlob(path) {
  const authToken = getStoredToken();
  const headers = authToken ? { Authorization: `Bearer ${authToken}` } : {};
  const response = await fetch(`${getApiBase()}${path}`, { headers });
  if (!response.ok) {
    if (response.status === 401 && authToken) {
      handleUnauthorized();
    }
    let message = `Download failed (${response.status}).`;
    try {
      const data = await response.json();
      message = formatErrorMessage(data, message);
    } catch {
      // ignore non-JSON body
    }
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return response.blob();
}
