export class ApiError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status = 0, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

export type ApiRequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
  headers?: Record<string, string>;
};

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
export const API_BASE_URL = (rawBaseUrl || "").replace(/\/$/, "");
const timeoutMs = Number(import.meta.env.VITE_API_TIMEOUT_MS || 10000);
const TOKEN_STORAGE_KEY = "pk_access_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  }
}

export function clearStoredToken(): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function validateJsonBody(body: unknown) {
  if (body === undefined) return undefined;
  try {
    return JSON.stringify(body);
  } catch {
    throw new ApiError("The request body could not be serialized.", 0);
  }
}

async function parseResponse(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

export async function apiRequest<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
  if (!API_BASE_URL) {
    throw new ApiError("VITE_API_BASE_URL is not configured.", 0);
  }

  if (!/^\/(?!\/)/.test(path)) {
    throw new ApiError("API paths must start with a single slash.", 0);
  }

  const timeoutController = new AbortController();
  const combinedController = options.signal
    ? AbortSignal.any([options.signal, timeoutController.signal])
    : timeoutController.signal;
  const timeoutId = window.setTimeout(() => timeoutController.abort(), timeoutMs);

  try {
    const token = getStoredToken();
    const response = await fetch(`${API_BASE_URL}${path}`, {
      method: options.method || "GET",
      headers: {
        Accept: "application/json",
        ...(options.body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(options.headers || {}),
      },
      body: validateJsonBody(options.body),
      signal: combinedController,
    });

    const payload = await parseResponse(response);
    if (!response.ok) {
      if (
        response.status === 401 &&
        typeof window !== "undefined" &&
        !path.startsWith("/api/v1/auth/login") &&
        !path.startsWith("/api/v1/auth/register")
      ) {
        clearStoredToken();
        window.dispatchEvent(new CustomEvent("pk:unauthorized"));
      }

      const details = typeof payload === "object" && payload !== null ? payload : { message: payload };
      const detailRecord = details as Record<string, unknown>;
      const message =
        (typeof detailRecord.detail === "string" && detailRecord.detail) ||
        (typeof detailRecord.message === "string" && detailRecord.message) ||
        (typeof detailRecord.error === "string" && detailRecord.error) ||
        `Backend request failed (${response.status}).`;
      throw new ApiError(message, response.status, details);
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError(`Backend request timed out after ${timeoutMs} ms.`, 408);
    }
    throw new ApiError("Unable to communicate with the backend.", 0, error);
  } finally {
    window.clearTimeout(timeoutId);
  }
}

export const api = {
  get: <T>(path: string, options?: Omit<ApiRequestOptions, "method" | "body">) =>
    apiRequest<T>(path, { ...options, method: "GET" }),
  post: <T>(path: string, body: unknown, options?: Omit<ApiRequestOptions, "method" | "body">) =>
    apiRequest<T>(path, { ...options, method: "POST", body }),
  put: <T>(path: string, body: unknown, options?: Omit<ApiRequestOptions, "method" | "body">) =>
    apiRequest<T>(path, { ...options, method: "PUT", body }),
  patch: <T>(path: string, body: unknown, options?: Omit<ApiRequestOptions, "method" | "body">) =>
    apiRequest<T>(path, { ...options, method: "PATCH", body }),
  delete: <T>(path: string, options?: Omit<ApiRequestOptions, "method" | "body">) =>
    apiRequest<T>(path, { ...options, method: "DELETE" }),
};
