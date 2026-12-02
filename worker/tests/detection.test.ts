import { describe, expect, it } from "vitest";
import { loadSettings } from "../src/config";
import { LanguageDetectionService } from "../src/detection";
import {
  EmptyTextError,
  InsufficientTextForDetectionError,
  TextTooLongError,
} from "../src/errors";

describe("Edge Language Detection Service (eld/medium + 3-state reliability)", () => {
  const settings = loadSettings({ APP_ENV: "testing" });
  const service = new LanguageDetectionService(settings);

  it("reports 60 supported languages with bilingual names and operational health", () => {
    const catalog = service.getSupportedLanguages();
    expect(catalog.engine).toBe("eld-medium");
    expect(catalog.total).toBe(60);
    expect(catalog.languages).toHaveLength(60);

    const spanish = catalog.languages.find((l) => l.code === "es");
    expect(spanish).toEqual({
      code: "es",
      name: "Español",
      name_en: "Spanish",
    });

    const health = service.getHealth();
    expect(health.status).toBe("operational");
    expect(health.available).toBe(true);
    expect(health.supported_languages_count).toBe(60);
  });

  it.each([
    "Hello",
    "Hello!",
    "Hola",
    "Bonjour",
    "Ciao",
    "Danke",
  ])(
    "classifies isolated short word '%s' as undetermined (never false-positive 100%%)",
    (shortWord) => {
      const result = service.detectLanguage(shortWord);
      expect(result.detection_status).toBe("undetermined");
      expect(result.detected_language).toBeNull();
      expect(result.language_code).toBeNull();
      expect(result.confidence).toBeNull();
      expect(result.is_reliable).toBe(false);
      expect(result.candidates).toEqual([]);
      expect(result.status_message).toMatch(/No se puede determinar/i);
    },
  );

  it.each([
    ["Thank you", "en"],
    ["Good morning", "en"],
    ["Buenos días", "es"],
    ["Je vous remercie", "fr"],
    ["Ich verstehe nicht", "de"],
  ])(
    "classifies short multi-word phrase '%s' as uncertain with calibrated confidence <= 85%%",
    (phrase, expectedLang) => {
      const result = service.detectLanguage(phrase);
      expect(result.detection_status).toBe("uncertain");
      expect(result.language_code).toBe(expectedLang);
      expect(result.is_reliable).toBe(false);
      expect(result.confidence).not.toBeNull();
      expect(result.confidence as number).toBeGreaterThan(0.5);
      expect(result.confidence as number).toBeLessThanOrEqual(0.85);
      expect(result.warnings.some((w) => w.code === "SHORT_TEXT")).toBe(true);
      expect(result.candidates.length).toBeGreaterThan(0);
    },
  );

  it.each([
    ["Hola, ¿cómo estás hoy? Espero que todo vaya muy bien por allí.", "es"],
    ["Hello, how are you doing today? I hope everything is going well.", "en"],
    ["Bonjour, comment allez-vous aujourd'hui ? J'espère que tout va bien.", "fr"],
    ["Guten Tag, wie geht es Ihnen heute? Ich hoffe, es geht Ihnen gut.", "de"],
    ["Ciao, come stai oggi? Spero che tutto vada benissimo per te.", "it"],
    ["Olá, tudo bem com você hoje? Espero que o seu dia esteja ótimo.", "pt"],
    ["Привет, как у тебя дела сегодня? Надеюсь, что всё хорошо.", "ru"],
    ["こんにちは、今日は元気ですか？良い一日になりますように。", "ja"],
    ["你好，你今天过得怎么样？希望你今天一切顺利。", "zh"],
    ["مرحبا كيف حالك اليوم؟ أتمنى أن يكون يومك سعيدا ومليئا بالنجاح.", "ar"],
    ["Καλημέρα, πώς είστε σήμερα; Ελπίζω να έχετε μια υπέροχη μέρα.", "el"],
  ])(
    "confirms natural multi-word sentence in '%s' -> '%s'",
    (sentence, expectedLang) => {
      const result = service.detectLanguage(sentence);
      expect(result.detection_status).toBe("confirmed");
      expect(result.language_code).toBe(expectedLang);
      expect(result.is_reliable).toBe(true);
      expect(result.confidence).not.toBeNull();
      expect(result.confidence as number).toBeGreaterThanOrEqual(0.8);
      expect(result.confidence as number).toBeLessThanOrEqual(0.98);
      expect(result.warnings).toEqual([]);
    },
  );

  it("rejects empty text, numbers/symbols-only input, and overly long text", () => {
    expect(() => service.detectLanguage("   ")).toThrow(EmptyTextError);
    expect(() => service.detectLanguage("12345 !!! ???")).toThrow(
      InsufficientTextForDetectionError,
    );
    expect(() =>
      service.detectLanguage("a".repeat(settings.maxTextLength + 1)),
    ).toThrow(TextTooLongError);
  });

  it("executes synchronously well under the 10ms Cloudflare Workers Free CPU budget", () => {
    const start = performance.now();
    const res = service.detectLanguage(
      "Esta es una frase de prueba en español para comprobar el tiempo de ejecución en el edge.",
    );
    const elapsedMs = performance.now() - start;
    expect(res.language_code).toBe("es");
    expect(elapsedMs).toBeLessThan(10);
  });
});
