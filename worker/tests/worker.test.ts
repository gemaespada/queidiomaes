import { describe, expect, it, vi } from "vitest";
import { createWorkerHandler } from "../src/index";
import type { WorkerEnv, WorkersAiBinding } from "../src/types";

const MOCK_CTX = {} as ExecutionContext;

async function dispatch(
  worker: ReturnType<typeof createWorkerHandler>,
  req: Request,
  env: WorkerEnv,
): Promise<Response> {
  return worker.fetch!(
    req as unknown as Parameters<NonNullable<typeof worker.fetch>>[0],
    env,
    MOCK_CTX,
  );
}

function createTestEnv(overrides: Partial<WorkerEnv> = {}): WorkerEnv {
  const ai: WorkersAiBinding = {
    run: vi.fn(async (_model, input) => ({
      translated_text: `[${input.source_lang}->${input.target_lang}] ${input.text}`,
    })),
  };

  const assets = {
    fetch: vi.fn(
      async (req: Request) =>
        new Response(`<!doctype html><title>queidiomaes</title><!-- ${new URL(req.url).pathname} -->`, {
          status: 200,
          headers: { "Content-Type": "text/html; charset=utf-8" },
        }),
    ),
  } as unknown as Fetcher;

  return {
    APP_NAME: "queidiomaes",
    APP_VERSION: "2.0.0",
    APP_ENV: "testing",
    MAX_TEXT_LENGTH: "10000",
    MAX_REQUEST_BODY_BYTES: "65536",
    AI: ai,
    ASSETS: assets,
    ...overrides,
  };
}

describe("Cloudflare Worker HTTP Router & Security Integration", () => {
  const worker = createWorkerHandler();

  it("serves GET /health with runtime='cloudflare-workers' and security headers", async () => {
    const env = createTestEnv();
    const req = new Request("https://queidiomaes.example.workers.dev/health");
    const res = await dispatch(worker, req, env);

    expect(res.status).toBe(200);
    expect(res.headers.get("X-Content-Type-Options")).toBe("nosniff");
    expect(res.headers.get("X-Frame-Options")).toBe("DENY");
    expect(res.headers.get("Referrer-Policy")).toBe("no-referrer");
    expect(res.headers.get("Cache-Control")).toBe("no-store");
    expect(res.headers.get("X-Request-ID")).toBeTruthy();

    const body = (await res.json()) as Record<string, unknown>;
    expect(body.status).toBe("healthy");
    expect(body.runtime).toBe("cloudflare-workers");
    expect(body.detection_available).toBe(true);
    expect(body.translation_available).toBe(true);
  });

  it("serves GET /languages/detection and GET /languages/translation", async () => {
    const env = createTestEnv();
    const detRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/languages/detection"),
      env,
    );
    expect(detRes.status).toBe(200);
    const detBody = (await detRes.json()) as { total: number; engine: string };
    expect(detBody.total).toBe(60);
    expect(detBody.engine).toBe("eld-medium");

    const transRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/languages/translation"),
      env,
    );
    expect(transRes.status).toBe(200);
    const transBody = (await transRes.json()) as {
      all_pairs_direct: boolean;
      translatable_languages_count: number;
      total_pairs_count: number;
    };
    expect(transBody.all_pairs_direct).toBe(true);
    expect(transBody.translatable_languages_count).toBe(100);
    expect(transBody.total_pairs_count).toBe(9900);
  });

  it("handles POST /detect across all 3 states and POST /translate end-to-end", async () => {
    const env = createTestEnv();

    // 1. Undetermined
    const shortRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/detect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: "Hello" }),
      }),
      env,
    );
    expect(shortRes.status).toBe(200);
    const shortBody = (await shortRes.json()) as {
      detection_status: string;
      language_code: string | null;
    };
    expect(shortBody.detection_status).toBe("undetermined");
    expect(shortBody.language_code).toBeNull();

    // 2. Confirmed + auto translate
    const transRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text: "Buenos días, espero que tengas una excelente semana en el trabajo.",
          target_language: "en",
        }),
      }),
      env,
    );
    expect(transRes.status).toBe(200);
    const transBody = (await transRes.json()) as {
      source_language_code: string;
      target_language_code: string;
      translated_text: string;
    };
    expect(transBody.source_language_code).toBe("es");
    expect(transBody.target_language_code).toBe("en");
    expect(transBody.translated_text).toContain("[es->en]");
  });

  it("enforces payload size limits (413), invalid JSON (400), and method checks (405)", async () => {
    const env = createTestEnv({ MAX_REQUEST_BODY_BYTES: "1024" });

    // 413 Payload Too Large
    const bigRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/detect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: "x".repeat(2000) }),
      }),
      env,
    );
    expect(bigRes.status).toBe(413);
    const bigBody = (await bigRes.json()) as { error: { code: string } };
    expect(bigBody.error.code).toBe("PAYLOAD_TOO_LARGE");

    // 400 Invalid JSON
    const badJsonRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/detect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{invalid",
      }),
      env,
    );
    expect(badJsonRes.status).toBe(400);

    // 405 Method Not Allowed
    const badMethodRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/detect", {
        method: "GET",
      }),
      env,
    );
    expect(badMethodRes.status).toBe(405);
    expect(badMethodRes.headers.get("Allow")).toContain("POST");
  });

  it("handles strict CORS and delegates non-API routes to Static Assets SPA", async () => {
    const env = createTestEnv({
      APP_ENV: "production",
      CORS_ALLOWED_ORIGINS: "https://allowed.example.com",
    });

    // Disallowed origin gets no Access-Control-Allow-Origin header
    const blockedCors = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/health", {
        headers: { Origin: "https://evil.example.com" },
      }),
      env,
    );
    expect(blockedCors.headers.get("Access-Control-Allow-Origin")).toBeNull();

    // Allowed origin receives exact echo
    const allowedCors = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/health", {
        method: "OPTIONS",
        headers: { Origin: "https://allowed.example.com" },
      }),
      env,
    );
    expect(allowedCors.status).toBe(204);
    expect(allowedCors.headers.get("Access-Control-Allow-Origin")).toBe(
      "https://allowed.example.com",
    );

    // Static asset SPA fallback
    const spaRes = await dispatch(
      worker,
      new Request("https://queidiomaes.example.workers.dev/"),
      env,
    );
    expect(spaRes.status).toBe(200);
    expect(await spaRes.text()).toContain("<title>queidiomaes</title>");
  });
});
