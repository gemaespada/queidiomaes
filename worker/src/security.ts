/**
 * Security headers, strict CORS handling, and request payload size guards.
 * Privacy guarantee: user text and translation outputs are NEVER logged.
 */

import type { WorkerSettings } from "./config";
import { InvalidJsonError, PayloadTooLargeError } from "./errors";

const ALLOWED_METHODS = "GET, POST, OPTIONS";
const ALLOWED_HEADERS = "Content-Type, Accept, X-Request-ID";

const DEV_LOCAL_ORIGIN_RE = /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/;

export function generateRequestId(request: Request): string {
  const existing = request.headers.get("X-Request-ID");
  if (existing && /^[a-zA-Z0-9_-]{1,64}$/.test(existing)) {
    return existing;
  }
  return crypto.randomUUID();
}

export function resolveAllowedCorsOrigin(
  request: Request,
  settings: WorkerSettings,
): string | null {
  const origin = request.headers.get("Origin");
  if (!origin) {
    return null;
  }

  // Same-origin requests are always allowed
  try {
    const requestOrigin = new URL(request.url).origin;
    if (origin === requestOrigin) {
      return origin;
    }
  } catch {
    // Ignore malformed URL
  }

  if (settings.corsAllowedOrigins.includes(origin)) {
    return origin;
  }

  if (
    (settings.appEnv === "development" || settings.appEnv === "testing") &&
    DEV_LOCAL_ORIGIN_RE.test(origin)
  ) {
    return origin;
  }

  return null;
}

export function applySecurityAndCorsHeaders(
  headers: Headers,
  request: Request,
  settings: WorkerSettings,
  requestId: string,
): void {
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("X-Frame-Options", "DENY");
  headers.set("Referrer-Policy", "no-referrer");
  headers.set(
    "Permissions-Policy",
    "geolocation=(), microphone=(), camera=()",
  );
  headers.set("Cache-Control", "no-store");
  headers.set("X-Request-ID", requestId);

  const allowedOrigin = resolveAllowedCorsOrigin(request, settings);
  if (allowedOrigin) {
    headers.set("Access-Control-Allow-Origin", allowedOrigin);
    headers.set("Access-Control-Allow-Methods", ALLOWED_METHODS);
    headers.set("Access-Control-Allow-Headers", ALLOWED_HEADERS);
    headers.set("Vary", "Origin");
  }
}

export function jsonResponse(
  payload: unknown,
  status: number,
  request: Request,
  settings: WorkerSettings,
  requestId: string,
  extraHeaders?: Record<string, string>,
): Response {
  const headers = new Headers({
    "Content-Type": "application/json; charset=utf-8",
    ...(extraHeaders ?? {}),
  });
  applySecurityAndCorsHeaders(headers, request, settings, requestId);
  return new Response(JSON.stringify(payload), { status, headers });
}

export async function readJsonBodyWithLimit(
  request: Request,
  maxBytes: number,
): Promise<Record<string, unknown>> {
  const contentLengthHeader = request.headers.get("Content-Length");
  if (contentLengthHeader) {
    const declaredLength = Number.parseInt(contentLengthHeader, 10);
    if (!Number.isNaN(declaredLength) && declaredLength > maxBytes) {
      throw new PayloadTooLargeError(maxBytes);
    }
  }

  const rawText = await request.text();
  const byteLength = new TextEncoder().encode(rawText).byteLength;
  if (byteLength > maxBytes) {
    throw new PayloadTooLargeError(maxBytes);
  }

  if (!rawText.trim()) {
    throw new InvalidJsonError();
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(rawText);
  } catch {
    throw new InvalidJsonError();
  }

  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new InvalidJsonError();
  }

  return parsed as Record<string, unknown>;
}
