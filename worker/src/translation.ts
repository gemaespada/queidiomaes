/**
 * Modular translation service for Cloudflare Workers.
 *
 * Default production engine: Cloudflare Workers AI (`@cf/meta/m2m100-1.2b`),
 * Meta's MIT-licensed 1.2B many-to-many neural translation model supporting 100 languages
 * directly (9,900 direct pairs) with Zero Data Retention on Cloudflare's free tier
 * (10,000 Neurons/day, 0 EUR/month, no credit card required).
 */

import type { WorkerSettings } from "./config";
import {
  LanguageDetectionService,
  validateTextInput,
} from "./detection";
import {
  InvalidInputError,
  TranslationEngineUnavailableError,
  TranslationQuotaExceededError,
  TranslationServiceError,
  UndeterminedLanguageError,
  UnsupportedLanguagePairError,
} from "./errors";
import {
  isValidLanguageCodeFormat,
  M2M100_LANGUAGE_CODES,
  M2M100_LANGUAGE_SET,
  resolveTranslationCode,
  toLanguageInfo,
} from "./languages";
import type {
  TranslateRequest,
  TranslateResponse,
  TranslationComponentHealth,
  TranslationLanguagesResponse,
  WarningInfo,
  WorkersAiBinding,
} from "./types";

export const WORKERS_AI_MODEL_ID = "@cf/meta/m2m100-1.2b";
const MAX_CHUNK_CHARS = 1000;

export interface TranslationEngine {
  readonly id: string;
  isAvailable(): boolean;
  getSupportedLanguageCodes(): readonly string[];
  translate(
    text: string,
    sourceCode: string,
    targetCode: string,
  ): Promise<string>;
}

/**
 * Split long inputs on paragraph/sentence boundaries so each M2M-100 inference call
 * remains safely within the model's sequence length window.
 */
export function splitTextIntoChunks(
  text: string,
  maxChunkChars = MAX_CHUNK_CHARS,
): string[] {
  if (text.length <= maxChunkChars) {
    return [text];
  }

  const paragraphs = text.split(/\n{2,}/);
  const chunks: string[] = [];
  let current = "";

  const flush = () => {
    if (current.length > 0) {
      chunks.push(current);
      current = "";
    }
  };

  for (const rawParagraph of paragraphs) {
    const paragraph = rawParagraph.trim();
    if (!paragraph) {
      continue;
    }

    if (paragraph.length <= maxChunkChars) {
      if (current.length === 0) {
        current = paragraph;
      } else if (current.length + 2 + paragraph.length <= maxChunkChars) {
        current = `${current}\n\n${paragraph}`;
      } else {
        flush();
        current = paragraph;
      }
      continue;
    }

    // Paragraph itself exceeds maxChunkChars: split on sentence boundaries
    flush();
    const sentences = paragraph.match(/[^.!?。！？\n]+[.!?。！？\n]*|\S+/g) ?? [
      paragraph,
    ];
    let sentenceBuf = "";
    for (const sentence of sentences) {
      if (sentence.length > maxChunkChars) {
        if (sentenceBuf) {
          chunks.push(sentenceBuf.trim());
          sentenceBuf = "";
        }
        // Hard slice fallback for unbroken text
        for (let i = 0; i < sentence.length; i += maxChunkChars) {
          chunks.push(sentence.slice(i, i + maxChunkChars));
        }
      } else if (sentenceBuf.length + sentence.length <= maxChunkChars) {
        sentenceBuf += sentence;
      } else {
        if (sentenceBuf) {
          chunks.push(sentenceBuf.trim());
        }
        sentenceBuf = sentence;
      }
    }
    if (sentenceBuf.trim()) {
      chunks.push(sentenceBuf.trim());
    }
  }

  flush();
  return chunks.length > 0 ? chunks : [text];
}

function isQuotaOrRateLimitError(err: unknown): boolean {
  const message =
    err instanceof Error ? err.message.toLowerCase() : String(err).toLowerCase();
  return (
    message.includes("429") ||
    message.includes("quota") ||
    message.includes("neuron") ||
    message.includes("rate limit") ||
    message.includes("daily limit") ||
    message.includes("limit exceeded") ||
    message.includes("too many requests")
  );
}

export class CloudflareWorkersAiEngine implements TranslationEngine {
  public readonly id = WORKERS_AI_MODEL_ID;
  private readonly ai: WorkersAiBinding | undefined;

  constructor(ai: WorkersAiBinding | undefined) {
    this.ai = ai;
  }

  public isAvailable(): boolean {
    return Boolean(this.ai && typeof this.ai.run === "function");
  }

  public getSupportedLanguageCodes(): readonly string[] {
    return M2M100_LANGUAGE_CODES;
  }

  public async translate(
    text: string,
    sourceCode: string,
    targetCode: string,
  ): Promise<string> {
    if (!this.ai || typeof this.ai.run !== "function") {
      throw new TranslationEngineUnavailableError();
    }

    const chunks = splitTextIntoChunks(text, MAX_CHUNK_CHARS);
    const translatedChunks: string[] = [];

    for (const chunk of chunks) {
      let rawResponse: unknown;
      try {
        rawResponse = await this.ai.run(WORKERS_AI_MODEL_ID, {
          text: chunk,
          source_lang: sourceCode,
          target_lang: targetCode,
        });
      } catch (err) {
        if (isQuotaOrRateLimitError(err)) {
          throw new TranslationQuotaExceededError();
        }
        throw new TranslationServiceError();
      }

      const translatedText =
        rawResponse &&
        typeof rawResponse === "object" &&
        "translated_text" in rawResponse &&
        typeof (rawResponse as { translated_text?: unknown }).translated_text ===
          "string"
          ? (rawResponse as { translated_text: string }).translated_text
          : null;

      if (translatedText === null) {
        throw new TranslationServiceError(
          "El motor neuronal devolvió una respuesta incompleta.",
        );
      }
      translatedChunks.push(translatedText);
    }

    return translatedChunks.join("\n\n");
  }
}

export class TranslationService {
  private readonly settings: WorkerSettings;
  private readonly detectionService: LanguageDetectionService;
  private readonly engine: TranslationEngine;

  constructor(
    settings: WorkerSettings,
    detectionService: LanguageDetectionService,
    engine: TranslationEngine,
  ) {
    this.settings = settings;
    this.detectionService = detectionService;
    this.engine = engine;
  }

  public getHealth(): TranslationComponentHealth {
    const codes = this.engine.getSupportedLanguageCodes();
    const available = this.engine.isAvailable();
    const pairsCount = codes.length * Math.max(0, codes.length - 1);

    if (available) {
      return {
        status: "operational",
        available: true,
        engine_loaded: true,
        engine: this.engine.id,
        installed_models_count: 1,
        available_pairs_count: pairsCount,
        message: `Cloudflare Workers AI (${this.engine.id}) operational with ${codes.length} languages and ${pairsCount} direct many-to-many pairs.`,
      };
    }

    return {
      status: "unavailable",
      available: false,
      engine_loaded: false,
      engine: this.engine.id,
      installed_models_count: 0,
      available_pairs_count: 0,
      message:
        "Cloudflare Workers AI binding (env.AI) is not configured in this environment.",
    };
  }

  public getSupportedLanguages(): TranslationLanguagesResponse {
    const available = this.engine.isAvailable();
    const codes = this.engine.getSupportedLanguageCodes();
    const languages = codes.map((code) => toLanguageInfo(code));
    const totalPairs = codes.length * Math.max(0, codes.length - 1);

    return {
      engine: this.engine.id,
      available_engines: [this.engine.id],
      available,
      allow_pivot_translation: false,
      all_pairs_direct: true,
      installed_models_count: available ? 1 : 0,
      translatable_languages_count: languages.length,
      direct_pairs_count: totalPairs,
      pivot_pairs_count: 0,
      total_pairs_count: totalPairs,
      languages,
      source_languages: languages,
      target_languages: languages,
      // Omit enumerating 9,900 redundant pair objects; clients read `all_pairs_direct: true`
      direct_pairs: [],
      pivot_pairs: [],
      pairs: [],
      message: available
        ? `Traducción neuronal directa muchos-a-muchos mediante ${this.engine.id} (${languages.length} idiomas, ${totalPairs} pares directos).`
        : "El binding AI de Cloudflare Workers no está disponible en este entorno.",
    };
  }

  public async translateText(request: TranslateRequest): Promise<TranslateResponse> {
    const validatedText = validateTextInput(
      request.text,
      this.settings.minTextLength,
      this.settings.maxTextLength,
    );

    if (
      typeof request.target_language !== "string" ||
      request.target_language.trim().length === 0
    ) {
      throw new InvalidInputError(
        "El campo 'target_language' es obligatorio y debe ser un código de idioma válido.",
      );
    }
    if (!isValidLanguageCodeFormat(request.target_language)) {
      throw new InvalidInputError(
        `Formato de código de idioma de destino inválido: '${request.target_language}'.`,
      );
    }

    const targetCode = resolveTranslationCode(request.target_language);
    if (!M2M100_LANGUAGE_SET.has(targetCode)) {
      throw new UnsupportedLanguagePairError(
        request.source_language ?? "auto",
        targetCode,
        `El idioma de destino '${targetCode}' no está soportado por ${this.engine.id}.`,
      );
    }

    let sourceCode: string;
    let sourceDetectedAutomatically = false;
    let detectionConfidence: number | null = null;
    const warnings: WarningInfo[] = [];

    const hasManualSource =
      typeof request.source_language === "string" &&
      request.source_language.trim().length > 0;

    if (hasManualSource) {
      const rawSource = request.source_language as string;
      if (!isValidLanguageCodeFormat(rawSource)) {
        throw new InvalidInputError(
          `Formato de código de idioma de origen inválido: '${rawSource}'.`,
        );
      }
      sourceCode = resolveTranslationCode(rawSource);
    } else {
      const detection = this.detectionService.detectLanguage(validatedText);
      if (
        detection.detection_status === "undetermined" ||
        !detection.language_code
      ) {
        throw new UndeterminedLanguageError(
          detection.status_message ??
            "No se puede determinar con seguridad el idioma del texto. Escribe más contexto o selecciona manualmente el idioma de origen.",
          {
            detection_status: detection.detection_status,
            word_count: detection.word_count,
            alphabetic_char_count: detection.alphabetic_char_count,
          },
        );
      }
      sourceCode = resolveTranslationCode(detection.language_code);
      sourceDetectedAutomatically = true;
      detectionConfidence = detection.confidence;
      warnings.push(...detection.warnings);
    }

    const sourceInfo = toLanguageInfo(sourceCode);
    const targetInfo = toLanguageInfo(targetCode);

    // Identity short-circuit: avoid spending Workers AI Neurons when source === target
    if (sourceCode === targetCode) {
      return {
        original_text: validatedText,
        translated_text: validatedText,
        source_language: sourceInfo,
        source_language_code: sourceInfo.code,
        source_language_name: sourceInfo.name,
        source_language_name_en: sourceInfo.name_en,
        target_language: targetInfo,
        target_language_code: targetInfo.code,
        target_language_name: targetInfo.name,
        target_language_name_en: targetInfo.name_en,
        source_detected_automatically: sourceDetectedAutomatically,
        detection_confidence: detectionConfidence,
        is_direct_translation: true,
        is_pivot_translation: false,
        is_identity_translation: true,
        route_type: "identity",
        intermediate_languages: [],
        route_codes: [sourceInfo.code],
        steps_count: 0,
        engine: this.engine.id,
        warnings,
        info: "El idioma de origen y destino coinciden; se devuelve el texto original sin consumir cuota de traducción.",
      };
    }

    if (!M2M100_LANGUAGE_SET.has(sourceCode)) {
      throw new UnsupportedLanguagePairError(
        sourceCode,
        targetCode,
        `El idioma de origen '${sourceInfo.name}' (${sourceCode}) solo está disponible para detección y no está soportado por ${this.engine.id}.`,
      );
    }

    const translatedText = await this.engine.translate(
      validatedText,
      sourceCode,
      targetCode,
    );

    return {
      original_text: validatedText,
      translated_text: translatedText,
      source_language: sourceInfo,
      source_language_code: sourceInfo.code,
      source_language_name: sourceInfo.name,
      source_language_name_en: sourceInfo.name_en,
      target_language: targetInfo,
      target_language_code: targetInfo.code,
      target_language_name: targetInfo.name,
      target_language_name_en: targetInfo.name_en,
      source_detected_automatically: sourceDetectedAutomatically,
      detection_confidence: detectionConfidence,
      is_direct_translation: true,
      is_pivot_translation: false,
      is_identity_translation: false,
      route_type: "direct",
      intermediate_languages: [],
      route_codes: [sourceInfo.code, targetInfo.code],
      steps_count: 1,
      engine: this.engine.id,
      warnings,
      info: null,
    };
  }
}
