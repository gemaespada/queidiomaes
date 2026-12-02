/**
 * Runtime configuration loader for the Cloudflare Worker.
 * Parses environment bindings with safe defaults and enforces production security checks.
 */

import type { WorkerEnv } from "./types";

export type AppEnvironment = "development" | "testing" | "staging" | "production";
export type AppRuntime = "cloudflare-workers" | "cloudflare-pages";

export interface WorkerSettings {
  appName: string;
  appVersion: string;
  appEnv: AppEnvironment;
  appRuntime: AppRuntime;
  minTextLength: number;
  maxTextLength: number;
  maxRequestBodyBytes: number;
  shortTextWarningThreshold: number;
  minCharsForDetection: number;
  minCharsSingleWordDetection: number;
  minWordsForDetection: number;
  minWordsForConfirmedDetection: number;
  undeterminedConfidenceThreshold: number;
  lowConfidenceThreshold: number;
  ambiguityGapThreshold: number;
  corsAllowedOrigins: string[];
}

function parseIntSetting(
  raw: string | undefined,
  fallback: number,
  min: number,
  max: number,
): number {
  if (!raw || raw.trim().length === 0) {
    return fallback;
  }
  const parsed = Number.parseInt(raw.trim(), 10);
  if (Number.isNaN(parsed) || parsed < min || parsed > max) {
    return fallback;
  }
  return parsed;
}

function parseFloatSetting(
  raw: string | undefined,
  fallback: number,
  min: number,
  max: number,
): number {
  if (!raw || raw.trim().length === 0) {
    return fallback;
  }
  const parsed = Number.parseFloat(raw.trim());
  if (Number.isNaN(parsed) || parsed < min || parsed > max) {
    return fallback;
  }
  return parsed;
}

function parseOriginList(raw: string | undefined): string[] {
  if (!raw || raw.trim().length === 0) {
    return [];
  }
  const trimmed = raw.trim();
  if (trimmed.startsWith("[") && trimmed.endsWith("]")) {
    try {
      const parsed: unknown = JSON.parse(trimmed);
      if (Array.isArray(parsed)) {
        return parsed
          .map((item) => String(item).trim())
          .filter((item) => item.length > 0);
      }
    } catch {
      // Fallback to comma-separated parsing
    }
  }
  return trimmed
    .split(",")
    .map((part) => part.trim())
    .filter((part) => part.length > 0);
}

function parseEnvironment(raw: string | undefined): AppEnvironment {
  const normalized = (raw ?? "production").trim().toLowerCase();
  if (
    normalized === "development" ||
    normalized === "testing" ||
    normalized === "staging" ||
    normalized === "production"
  ) {
    return normalized;
  }
  return "production";
}

function parseRuntime(raw: string | undefined): AppRuntime {
  const normalized = (raw ?? "cloudflare-workers").trim().toLowerCase();
  if (normalized === "cloudflare-pages") {
    return "cloudflare-pages";
  }
  return "cloudflare-workers";
}

export function loadSettings(env: WorkerEnv): WorkerSettings {
  const appEnv = parseEnvironment(env.APP_ENV);
  const appRuntime = parseRuntime(env.APP_RUNTIME);
  const corsAllowedOrigins = parseOriginList(env.CORS_ALLOWED_ORIGINS);

  if (appEnv === "production" && corsAllowedOrigins.includes("*")) {
    throw new Error(
      "Wildcard '*' in CORS_ALLOWED_ORIGINS is forbidden in production environment.",
    );
  }

  const minTextLength = parseIntSetting(env.MIN_TEXT_LENGTH, 1, 1, 1000);
  const maxTextLength = parseIntSetting(env.MAX_TEXT_LENGTH, 10000, 10, 500000);

  return {
    appName: (env.APP_NAME ?? "queidiomaes").trim() || "queidiomaes",
    appVersion: (env.APP_VERSION ?? "2.0.0").trim() || "2.0.0",
    appEnv,
    appRuntime,
    minTextLength: Math.min(minTextLength, maxTextLength),
    maxTextLength,
    maxRequestBodyBytes: parseIntSetting(
      env.MAX_REQUEST_BODY_BYTES,
      65536,
      1024,
      10485760,
    ),
    shortTextWarningThreshold: parseIntSetting(
      env.SHORT_TEXT_WARNING_THRESHOLD,
      20,
      1,
      500,
    ),
    minCharsForDetection: parseIntSetting(env.MIN_CHARS_FOR_DETECTION, 8, 1, 100),
    minCharsSingleWordDetection: parseIntSetting(
      env.MIN_CHARS_SINGLE_WORD_DETECTION,
      12,
      1,
      100,
    ),
    minWordsForDetection: parseIntSetting(env.MIN_WORDS_FOR_DETECTION, 2, 1, 20),
    minWordsForConfirmedDetection: parseIntSetting(
      env.MIN_WORDS_FOR_CONFIRMED_DETECTION,
      3,
      1,
      50,
    ),
    undeterminedConfidenceThreshold: parseFloatSetting(
      env.UNDETERMINED_CONFIDENCE_THRESHOLD,
      0.5,
      0,
      1,
    ),
    lowConfidenceThreshold: parseFloatSetting(
      env.LOW_CONFIDENCE_THRESHOLD,
      0.75,
      0,
      1,
    ),
    ambiguityGapThreshold: parseFloatSetting(
      env.AMBIGUITY_GAP_THRESHOLD,
      0.15,
      0,
      1,
    ),
    corsAllowedOrigins,
  };
}
