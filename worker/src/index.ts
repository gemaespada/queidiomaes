/**
 * Cloudflare Worker entrypoint for queidiomaes.
 *
 * Serves:
 *   - Edge REST API:
 *       GET  /health
 *       GET  /languages/detection
 *       GET  /languages/translation
 *       POST /detect
 *       POST /translate
 *   - Static React/Vite SPA via Cloudflare Workers Static Assets (`env.ASSETS`).
 *
 * Privacy: No user-submitted texts or translations are logged or persisted.
 */

import { loadSettings } from "./config";
import {
  type DetectionBackend,
  LanguageDetectionService,
} from "./detection";
import {
  ApiError,
  MethodNotAllowedError,
  NotFoundError,
} from "./errors";
import {
  applySecurityAndCorsHeaders,
  generateRequestId,
  jsonResponse,
  readJsonBodyWithLimit,
} from "./security";
import {
  CloudflareWorkersAiEngine,
  type TranslationEngine,
  TranslationService,
} from "./translation";
import type { HealthResponse, TranslateRequest, WorkerEnv } from "./types";

const API_PATHS = new Set<string>([
  "/health",
  "/languages/detection",
  "/languages/translation",
  "/detect",
  "/translate",
]);

export interface WorkerDependencies {
  detectionBackend?: DetectionBackend;
  translationEngine?: TranslationEngine;
}

function normalizePath(pathname: string): string {
  if (pathname.length > 1 && pathname.endsWith("/")) {
    return pathname.slice(0, -1);
  }
  return pathname;
}

export function createWorkerHandler(
  deps?: WorkerDependencies,
): ExportedHandler<WorkerEnv> {
  return {
    async fetch(
      request: Request,
      env: WorkerEnv,
      _ctx: ExecutionContext,
    ): Promise<Response> {
      const url = new URL(request.url);
      const pathname = normalizePath(url.pathname);
      const method = request.method.toUpperCase();

      // Delegate non-API paths directly to Cloudflare Workers Static Assets (React SPA)
      if (!API_PATHS.has(pathname)) {
        if (env.ASSETS && typeof env.ASSETS.fetch === "function") {
          return env.ASSETS.fetch(request);
        }
        const settings = loadSettings(env);
        const requestId = generateRequestId(request);
        return jsonResponse(
          new NotFoundError(pathname).toJSON(),
          404,
          request,
          settings,
          requestId,
        );
      }

      const settings = loadSettings(env);
      const requestId = generateRequestId(request);

      // Handle CORS preflight cleanly
      if (method === "OPTIONS") {
        const headers = new Headers();
        applySecurityAndCorsHeaders(headers, request, settings, requestId);
        return new Response(null, { status: 204, headers });
      }

      const detectionService = new LanguageDetectionService(
        settings,
        deps?.detectionBackend,
      );
      const translationEngine =
        deps?.translationEngine ?? new CloudflareWorkersAiEngine(env.AI);
      const translationService = new TranslationService(
        settings,
        detectionService,
        translationEngine,
      );

      try {
        if (pathname === "/health") {
          if (method !== "GET") {
            throw new MethodNotAllowedError(method, ["GET", "OPTIONS"]);
          }
          const detectionHealth = detectionService.getHealth();
          const translationHealth = translationService.getHealth();
          let overallStatus: HealthResponse["status"];
          if (detectionHealth.available && translationHealth.available) {
            overallStatus = "healthy";
          } else if (detectionHealth.available || translationHealth.available) {
            overallStatus = "degraded";
          } else {
            overallStatus = "unhealthy";
          }

          const payload: HealthResponse = {
            status: overallStatus,
            app_name: settings.appName,
            version: settings.appVersion,
            environment: settings.appEnv,
            runtime: settings.appRuntime,
            detection_available: detectionHealth.available,
            translation_available: translationHealth.available,
            components: {
              detection: detectionHealth,
              translation: translationHealth,
            },
          };
          return jsonResponse(payload, 200, request, settings, requestId);
        }

        if (pathname === "/languages/detection") {
          if (method !== "GET") {
            throw new MethodNotAllowedError(method, ["GET", "OPTIONS"]);
          }
          const payload = detectionService.getSupportedLanguages();
          return jsonResponse(payload, 200, request, settings, requestId);
        }

        if (pathname === "/languages/translation") {
          if (method !== "GET") {
            throw new MethodNotAllowedError(method, ["GET", "OPTIONS"]);
          }
          const payload = translationService.getSupportedLanguages();
          return jsonResponse(payload, 200, request, settings, requestId);
        }

        if (pathname === "/detect") {
          if (method !== "POST") {
            throw new MethodNotAllowedError(method, ["POST", "OPTIONS"]);
          }
          const body = await readJsonBodyWithLimit(
            request,
            settings.maxRequestBodyBytes,
          );
          const payload = detectionService.detectLanguage(body.text);
          return jsonResponse(payload, 200, request, settings, requestId);
        }

        if (pathname === "/translate") {
          if (method !== "POST") {
            throw new MethodNotAllowedError(method, ["POST", "OPTIONS"]);
          }
          const body = await readJsonBodyWithLimit(
            request,
            settings.maxRequestBodyBytes,
          );
          const translateReq: TranslateRequest = {
            text: body.text as string,
            target_language: body.target_language as string,
            source_language:
              body.source_language === undefined
                ? null
                : (body.source_language as string | null),
          };
          const payload = await translationService.translateText(translateReq);
          return jsonResponse(payload, 200, request, settings, requestId);
        }

        throw new NotFoundError(pathname);
      } catch (err) {
        if (err instanceof ApiError) {
          const extraHeaders =
            err.statusCode === 405 && Array.isArray(err.details.allowed_methods)
              ? { Allow: err.details.allowed_methods.join(", ") }
              : undefined;
          return jsonResponse(
            err.toJSON(),
            err.statusCode,
            request,
            settings,
            requestId,
            extraHeaders,
          );
        }

        // Never leak raw internal error messages or user input in 500 responses
        return jsonResponse(
          {
            error: {
              code: "INTERNAL_SERVER_ERROR",
              message: "Se produjo un error interno inesperado en el servicio.",
              details: {},
            },
          },
          500,
          request,
          settings,
          requestId,
        );
      }
    },
  };
}

const workerHandler = createWorkerHandler();
export default workerHandler;
