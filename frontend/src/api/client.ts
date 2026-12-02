/**
 * Centralized HTTP client for the queidiomaes API (Cloudflare Workers or local FastAPI).
 * Privacy note: user input texts are never logged to the browser console.
 */

import type {
  ApiErrorResponse,
  DetectRequest,
  DetectResponse,
  DetectionLanguagesResponse,
  HealthResponse,
  TranslateRequest,
  TranslateResponse,
  TranslationLanguagesResponse,
} from "../types/api";

const DEFAULT_DEV_API_BASE_URL = "http://127.0.0.1:8787";

export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL;
  if (typeof configured === "string" && configured.trim().length > 0) {
    return configured.trim().replace(/\/+$/, "");
  }
  // In production builds served by Cloudflare Workers Static Assets, API lives on same origin.
  if (!import.meta.env.DEV) {
    return "";
  }
  return DEFAULT_DEV_API_BASE_URL;
}

export function getDetectDebounceMs(): number {
  const raw = import.meta.env.VITE_DETECT_DEBOUNCE_MS;
  if (raw !== undefined) {
    const parsed = Number(raw);
    if (!Number.isNaN(parsed) && parsed >= 0 && parsed <= 5000) {
      return parsed;
    }
  }
  return 380;
}

export class BackendApiError extends Error {
  public readonly statusCode: number;
  public readonly errorCode: string;
  public readonly details: Record<string, unknown>;

  constructor(
    message: string,
    statusCode: number,
    errorCode = "API_ERROR",
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "BackendApiError";
    this.statusCode = statusCode;
    this.errorCode = errorCode;
    this.details = details;
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = `${getApiBaseUrl()}${path}`;
  let response: Response;

  try {
    response = await fetch(url, {
      ...options,
      headers: {
        Accept: "application/json",
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(options.headers ?? {}),
      },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw err;
    }
    throw new BackendApiError(
      "No se pudo conectar con el servidor de queidiomaes. Comprueba que el backend esté en ejecución.",
      0,
      "NETWORK_ERROR",
    );
  }

  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    if (!response.ok) {
      throw new BackendApiError(
        `Error inesperado del servidor (HTTP ${response.status}).`,
        response.status,
        `HTTP_${response.status}`,
      );
    }
  }

  if (!response.ok) {
    const errPayload = data as Partial<ApiErrorResponse> | null;
    const code = errPayload?.error?.code ?? `HTTP_${response.status}`;
    const message =
      errPayload?.error?.message ??
      `La solicitud no pudo completarse (HTTP ${response.status}).`;
    const details = errPayload?.error?.details ?? {};
    throw new BackendApiError(message, response.status, code, details);
  }

  return data as T;
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health", { method: "GET", signal });
}

export async function fetchDetectionLanguages(
  signal?: AbortSignal,
): Promise<DetectionLanguagesResponse> {
  return requestJson<DetectionLanguagesResponse>("/languages/detection", {
    method: "GET",
    signal,
  });
}

export async function fetchTranslationLanguages(
  signal?: AbortSignal,
): Promise<TranslationLanguagesResponse> {
  return requestJson<TranslationLanguagesResponse>("/languages/translation", {
    method: "GET",
    signal,
  });
}

export async function detectLanguage(
  payload: DetectRequest,
  signal?: AbortSignal,
): Promise<DetectResponse> {
  return requestJson<DetectResponse>("/detect", {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}

export async function translateText(
  payload: TranslateRequest,
  signal?: AbortSignal,
): Promise<TranslateResponse> {
  return requestJson<TranslateResponse>("/translate", {
    method: "POST",
    body: JSON.stringify(payload),
    signal,
  });
}
