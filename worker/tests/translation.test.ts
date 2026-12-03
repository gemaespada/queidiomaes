import { describe, expect, it, vi } from "vitest";
import { loadSettings } from "../src/config";
import { LanguageDetectionService } from "../src/detection";
import {
  TranslationEngineUnavailableError,
  TranslationQuotaExceededError,
  UndeterminedLanguageError,
  UnsupportedLanguagePairError,
} from "../src/errors";
import {
  CloudflareWorkersAiEngine,
  splitTextIntoChunks,
  TranslationService,
  WORKERS_AI_MODEL_ID,
} from "../src/translation";
import type { WorkersAiBinding } from "../src/types";

describe("Cloudflare Workers AI Translation Service (@cf/meta/m2m100-1.2b)", () => {
  const settings = loadSettings({ APP_ENV: "testing" });
  const detectionService = new LanguageDetectionService(settings);

  function createMockAi(
    handler: (
      model: string,
      input: { text: string; source_lang?: string; target_lang: string },
    ) => Promise<{ translated_text?: string }>,
  ): WorkersAiBinding {
    return {
      run: vi.fn(handler),
    };
  }

  it("exposes 100 official M2M-100 languages and 9,900 direct pairs with compact payload", () => {
    const ai = createMockAi(async () => ({ translated_text: "ok" }));
    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    const catalog = service.getSupportedLanguages();
    expect(catalog.engine).toBe(WORKERS_AI_MODEL_ID);
    expect(catalog.available).toBe(true);
    expect(catalog.all_pairs_direct).toBe(true);
    expect(catalog.translatable_languages_count).toBe(100);
    expect(catalog.direct_pairs_count).toBe(9900);
    expect(catalog.pivot_pairs_count).toBe(0);
    expect(catalog.total_pairs_count).toBe(9900);
    // Compact representation: does not blow up response with 9,900 objects
    expect(catalog.pairs).toEqual([]);
    expect(catalog.languages.find((l) => l.code === "ns")).toEqual({
      code: "ns",
      name: "Sotho septentrional",
      name_en: "Northern Sotho",
    });
  });

  it("auto-detects source language and invokes @cf/meta/m2m100-1.2b directly", async () => {
    const ai = createMockAi(async (model, input) => {
      expect(model).toBe(WORKERS_AI_MODEL_ID);
      expect(input.source_lang).toBe("es");
      expect(input.target_lang).toBe("fr");
      return { translated_text: "Bonjour tout le monde, comment allez-vous ?" };
    });

    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    const res = await service.translateText({
      text: "Hola a todo el mundo, ¿cómo estáis hoy?",
      target_language: "fr",
    });

    expect(res.source_detected_automatically).toBe(true);
    expect(res.source_language_code).toBe("es");
    expect(res.target_language_code).toBe("fr");
    expect(res.is_direct_translation).toBe(true);
    expect(res.is_pivot_translation).toBe(false);
    expect(res.route_type).toBe("direct");
    expect(res.route_codes).toEqual(["es", "fr"]);
    expect(res.translated_text).toBe(
      "Bonjour tout le monde, comment allez-vous ?",
    );
  });

  it("refuses auto-translation when source is undetermined ('Hello') and succeeds when user selects source manually", async () => {
    const ai = createMockAi(async (_model, input) => {
      expect(input.source_lang).toBe("en");
      expect(input.target_lang).toBe("es");
      return { translated_text: "Hola" };
    });
    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    // Without manual source -> 422 UndeterminedLanguageError (does NOT call Workers AI!)
    await expect(
      service.translateText({ text: "Hello", target_language: "es" }),
    ).rejects.toThrow(UndeterminedLanguageError);
    expect(ai.run).not.toHaveBeenCalled();

    // With manual source -> succeeds
    const manualRes = await service.translateText({
      text: "Hello",
      source_language: "en",
      target_language: "es",
    });
    expect(manualRes.source_detected_automatically).toBe(false);
    expect(manualRes.translated_text).toBe("Hola");
    expect(ai.run).toHaveBeenCalledTimes(1);
  });

  it("short-circuits identity translation without calling Workers AI", async () => {
    const ai = createMockAi(async () => ({ translated_text: "never called" }));
    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    const res = await service.translateText({
      text: "Hello, this is already written in English.",
      source_language: "en",
      target_language: "en",
    });

    expect(res.is_identity_translation).toBe(true);
    expect(res.route_type).toBe("identity");
    expect(res.steps_count).toBe(0);
    expect(res.translated_text).toBe(res.original_text);
    expect(ai.run).not.toHaveBeenCalled();
  });

  it("rejects detection-only source language (e.g. 'eu' Basque) cleanly with 422", async () => {
    const ai = createMockAi(async () => ({ translated_text: "ok" }));
    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    await expect(
      service.translateText({
        text: "Kaixo, egun on lagunak",
        source_language: "eu",
        target_language: "es",
      }),
    ).rejects.toThrow(UnsupportedLanguagePairError);
  });

  it("maps Cloudflare Workers AI daily Neurons exhaustion to friendly HTTP 429 error", async () => {
    const ai = createMockAi(async () => {
      throw new Error("429 Too Many Requests: Daily free neuron quota exceeded");
    });
    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    await expect(
      service.translateText({
        text: "Hello world from Cloudflare Workers",
        source_language: "en",
        target_language: "es",
      }),
    ).rejects.toThrow(TranslationQuotaExceededError);
  });

  it("returns 503 when Workers AI binding is missing", async () => {
    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(undefined),
    );

    expect(service.getHealth().available).toBe(false);
    await expect(
      service.translateText({
        text: "Hello world",
        source_language: "en",
        target_language: "es",
      }),
    ).rejects.toThrow(TranslationEngineUnavailableError);
  });

  it("splits long multi-paragraph texts into safe sentence chunks for M2M-100", async () => {
    const p1 = "Primera oración en español. ".repeat(30).trim();
    const p2 = "Segunda oración en español. ".repeat(30).trim();
    const chunks = splitTextIntoChunks(`${p1}\n\n${p2}`, 380);
    expect(chunks.length).toBeGreaterThanOrEqual(4);
    expect(chunks.length).toBeLessThanOrEqual(35);
    expect(chunks.every((c) => c.length <= 380)).toBe(true);
  });

  it("translates every sentence independently and preserves newlines, blank lines, and bullet prefixes", async () => {
    const seenInputs: string[] = [];
    const ai = createMockAi(async (_model, input) => {
      seenInputs.push(input.text);
      return { translated_text: `[EN:${input.text}]` };
    });

    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    const input =
      "Hola equipo.\n\nResumen de tareas:\n- Revisar el informe mensual\n- Enviar el correo al cliente\n\nMuchas gracias por vuestra ayuda.";
    const res = await service.translateText({
      text: input,
      source_language: "es",
      target_language: "en",
    });

    expect(seenInputs).toEqual([
      "Hola equipo.",
      "Resumen de tareas:",
      "Revisar el informe mensual",
      "Enviar el correo al cliente",
      "Muchas gracias por vuestra ayuda.",
    ]);
    expect(res.translated_text).toBe(
      "[EN:Hola equipo.]\n\n[EN:Resumen de tareas:]\n- [EN:Revisar el informe mensual]\n- [EN:Enviar el correo al cliente]\n\n[EN:Muchas gracias por vuestra ayuda.]",
    );
  });

  it("isolates each sentence in multi-sentence paragraphs without splitting abbreviations like Dr. or etc.", async () => {
    const seenInputs: string[] = [];
    const ai = createMockAi(async (_model, input) => {
      seenInputs.push(input.text);
      return { translated_text: `T(${input.text})` };
    });

    const service = new TranslationService(
      settings,
      detectionService,
      new CloudflareWorkersAiEngine(ai),
    );

    const res = await service.translateText({
      text: "El Dr. García llegó pronto. Trajo café, pan, etc. para todos. ¿Empezamos ya?",
      source_language: "es",
      target_language: "en",
    });

    expect(seenInputs).toEqual([
      "El Dr. García llegó pronto.",
      "Trajo café, pan, etc. para todos.",
      "¿Empezamos ya?",
    ]);
    expect(res.translated_text).toBe(
      "T(El Dr. García llegó pronto.) T(Trajo café, pan, etc. para todos.) T(¿Empezamos ya?)",
    );
  });
});
