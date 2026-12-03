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
/**
 * Maximum characters per single M2M-100 inference call.
 * Kept well below Cloudflare Workers AI's ~200 output token ceiling for M2M-100
 * to prevent mid-sentence truncation or dropped sentences.
 */
const MAX_SEGMENT_CHARS = 380;
/**
 * Safe cap on Workers AI calls per request (Cloudflare Workers Free Plan allows
 * up to 50 subrequests per invocation).
 */
const MAX_AI_SUBREQUESTS = 35;
/**
 * Concurrency window when translating multiple independent sentences.
 */
const TRANSLATION_CONCURRENCY = 5;

const HAS_LETTER_RE = /\p{L}/u;
const LIST_PREFIX_RE = /^(\s*(?:[-*•–—]|\d+[.)])\s+)(.+)$/;
const COMMON_ABBREVIATIONS = new Set([
  "sr",
  "sra",
  "srta",
  "dr",
  "dra",
  "mr",
  "mrs",
  "ms",
  "prof",
  "st",
  "vs",
  "etc",
  "ej",
  "fig",
  "no",
  "núm",
  "pág",
  "pag",
  "tel",
  "av",
  "avda",
  "c",
  "d",
  "u.s",
  "e.g",
  "i.e",
]);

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

interface TextSegment {
  text: string;
  translatable: boolean;
}

/**
 * Split a single long sentence (exceeding `maxChars`) on clause/whitespace boundaries.
 */
function splitLongSentence(sentence: string, maxChars: number): string[] {
  if (sentence.length <= maxChars) {
    return [sentence];
  }

  const pieces: string[] = [];
  let remaining = sentence;

  while (remaining.length > maxChars) {
    const window = remaining.slice(0, maxChars);
    // Prefer splitting after clause punctuation (; : ,) followed by space, then whitespace
    let splitIdx = -1;
    for (const pattern of [/[,;،、]\s+(?=[^\s])/g, /\s+(?=[^\s])/g]) {
      let match: RegExpExecArray | null;
      while ((match = pattern.exec(window)) !== null) {
        const end = match.index + match[0].length;
        if (end > maxChars * 0.35) {
          splitIdx = end;
        }
      }
      if (splitIdx !== -1) {
        break;
      }
    }

    if (splitIdx === -1) {
      splitIdx = maxChars;
    }

    pieces.push(remaining.slice(0, splitIdx));
    remaining = remaining.slice(splitIdx);
  }

  if (remaining.length > 0) {
    pieces.push(remaining);
  }

  return pieces;
}

/**
 * Split a single line (without newlines) into sentence-level segments while preserving
 * exact intervening whitespace and avoiding splits inside abbreviations or numbered prefixes.
 */
function splitLineIntoSegments(
  line: string,
  maxChars = MAX_SEGMENT_CHARS,
): TextSegment[] {
  if (!HAS_LETTER_RE.test(line)) {
    return [{ text: line, translatable: false }];
  }

  const segments: TextSegment[] = [];
  let body = line;

  // Preserve leading whitespace or list marker (e.g. "1. ", "- ", "• ") verbatim
  const listMatch = body.match(LIST_PREFIX_RE);
  if (listMatch) {
    segments.push({ text: listMatch[1], translatable: false });
    body = listMatch[2];
  } else {
    const leadingWs = body.match(/^\s+/);
    if (leadingWs) {
      segments.push({ text: leadingWs[0], translatable: false });
      body = body.slice(leadingWs[0].length);
    }
  }

  let trailingWs = "";
  const trailingMatch = body.match(/\s+$/);
  if (trailingMatch) {
    trailingWs = trailingMatch[0];
    body = body.slice(0, body.length - trailingWs.length);
  }

  if (!body) {
    if (trailingWs) {
      segments.push({ text: trailingWs, translatable: false });
    }
    return segments;
  }

  // Split into sentences on terminal punctuation (. ! ? … 。 ！ ？) followed by space or CJK boundary
  const sentenceParts: Array<{ sentence: string; separator: string }> = [];
  const boundaryRe = /([.!?…]+["'”’)\]]*)(\s+)|([。！？]+["'”’）」』】]*)(\s*)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = boundaryRe.exec(body)) !== null) {
    const punct = match[1] ?? match[3] ?? "";
    const sep = match[2] ?? match[4] ?? "";
    const endOfSentence = match.index + punct.length;
    const candidate = body.slice(lastIndex, endOfSentence);

    // Avoid splitting on common abbreviations (e.g., "Dr.", "etc.") or standalone list numbers ("1.")
    if (punct.startsWith(".") && !punct.startsWith("...")) {
      const beforeDot = candidate.slice(0, candidate.length - punct.length);
      const lastToken = beforeDot.match(/[\p{L}\d.]+$/u)?.[0]?.toLowerCase() ?? "";
      const isShortNumber = /^\d{1,3}$/.test(lastToken);
      const isInitial = /^\p{L}$/u.test(lastToken);
      if (
        isShortNumber ||
        isInitial ||
        COMMON_ABBREVIATIONS.has(lastToken)
      ) {
        continue;
      }
    }

    if (endOfSentence > lastIndex) {
      sentenceParts.push({ sentence: candidate, separator: sep });
      lastIndex = endOfSentence + sep.length;
    }
  }

  if (lastIndex < body.length) {
    sentenceParts.push({ sentence: body.slice(lastIndex), separator: "" });
  }

  for (const { sentence, separator } of sentenceParts) {
    if (sentence.length > maxChars) {
      const subParts = splitLongSentence(sentence, maxChars);
      for (const sub of subParts) {
        const leadSub = sub.match(/^\s+/)?.[0] ?? "";
        const trailSub = sub.match(/\s+$/)?.[0] ?? "";
        const core = sub.slice(leadSub.length, sub.length - trailSub.length);
        if (leadSub) {
          segments.push({ text: leadSub, translatable: false });
        }
        if (core) {
          segments.push({
            text: core,
            translatable: HAS_LETTER_RE.test(core),
          });
        }
        if (trailSub) {
          segments.push({ text: trailSub, translatable: false });
        }
      }
    } else if (sentence.length > 0) {
      segments.push({
        text: sentence,
        translatable: HAS_LETTER_RE.test(sentence),
      });
    }

    if (separator) {
      segments.push({ text: separator, translatable: false });
    }
  }

  if (trailingWs) {
    segments.push({ text: trailingWs, translatable: false });
  }

  return segments;
}

/**
 * Segment text into translatable sentence units and verbatim formatting separators
 * (newlines, spaces, list markers). Because M2M-100 is a sentence-level seq2seq model
 * with a ~200 output token limit on Cloudflare Workers AI, translating sentence-by-sentence
 * prevents dropped or truncated sentences and preserves paragraph/line formatting.
 *
 * If an input has more than `maxCalls` sentences, adjacent sentences within the same line
 * are gently merged (never exceeding `maxChunkChars`) so requests stay within Cloudflare
 * Workers' subrequest limit.
 */
function buildTranslationSegments(
  text: string,
  maxChunkChars = MAX_SEGMENT_CHARS,
  maxCalls = MAX_AI_SUBREQUESTS,
): TextSegment[] {
  const segments: TextSegment[] = [];
  // Preserve exact newline sequences (\r\n, \n, \n\n, etc.)
  const lineTokens = text.split(/(\r?\n)/);

  for (const token of lineTokens) {
    if (token === "") {
      continue;
    }
    if (token === "\n" || token === "\r\n") {
      segments.push({ text: token, translatable: false });
      continue;
    }
    segments.push(...splitLineIntoSegments(token, maxChunkChars));
  }

  // Merge adjacent same-line sentences ONLY if translatable count exceeds safe subrequest cap
  let translatableCount = segments.filter((s) => s.translatable).length;
  if (translatableCount <= maxCalls) {
    return segments;
  }

  const compacted: TextSegment[] = [];
  let i = 0;
  while (i < segments.length) {
    const seg = segments[i];
    if (!seg.translatable) {
      compacted.push(seg);
      i += 1;
      continue;
    }

    let mergedText = seg.text;
    let nextIdx = i + 1;

    while (
      translatableCount > maxCalls &&
      nextIdx + 1 < segments.length &&
      !segments[nextIdx].translatable &&
      !/[\r\n]/.test(segments[nextIdx].text) &&
      segments[nextIdx + 1].translatable &&
      mergedText.length +
        segments[nextIdx].text.length +
        segments[nextIdx + 1].text.length <=
        maxChunkChars
    ) {
      mergedText += segments[nextIdx].text + segments[nextIdx + 1].text;
      nextIdx += 2;
      translatableCount -= 1;
    }

    compacted.push({ text: mergedText, translatable: true });
    i = nextIdx;
  }

  // Fallback: if still above maxCalls across many short lines, merge adjacent lines within maxChunkChars
  if (translatableCount <= maxCalls) {
    return compacted;
  }

  const lineMerged: TextSegment[] = [];
  let k = 0;
  while (k < compacted.length) {
    const seg = compacted[k];
    if (!seg.translatable) {
      lineMerged.push(seg);
      k += 1;
      continue;
    }

    let mergedText = seg.text;
    let nextIdx = k + 1;

    while (
      translatableCount > maxCalls &&
      nextIdx + 1 < compacted.length &&
      !compacted[nextIdx].translatable &&
      compacted[nextIdx + 1].translatable &&
      mergedText.length +
        compacted[nextIdx].text.length +
        compacted[nextIdx + 1].text.length <=
        maxChunkChars
    ) {
      mergedText += compacted[nextIdx].text + compacted[nextIdx + 1].text;
      nextIdx += 2;
      translatableCount -= 1;
    }

    lineMerged.push({ text: mergedText, translatable: true });
    k = nextIdx;
  }

  return lineMerged;
}

/**
 * Split input into ordered translatable chunks (sentences/clauses <= `maxChunkChars`).
 * Exported for unit testing and inspection.
 */
export function splitTextIntoChunks(
  text: string,
  maxChunkChars = MAX_SEGMENT_CHARS,
): string[] {
  const chunks = buildTranslationSegments(text, maxChunkChars)
    .filter((seg) => seg.translatable)
    .map((seg) => seg.text);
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

  private async translateSingleSegment(
    segmentText: string,
    sourceCode: string,
    targetCode: string,
  ): Promise<string> {
    if (!this.ai || typeof this.ai.run !== "function") {
      throw new TranslationEngineUnavailableError();
    }

    let rawResponse: unknown;
    try {
      rawResponse = await this.ai.run(WORKERS_AI_MODEL_ID, {
        text: segmentText,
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

    return translatedText;
  }

  public async translate(
    text: string,
    sourceCode: string,
    targetCode: string,
  ): Promise<string> {
    if (!this.ai || typeof this.ai.run !== "function") {
      throw new TranslationEngineUnavailableError();
    }

    const segments = buildTranslationSegments(
      text,
      MAX_SEGMENT_CHARS,
      MAX_AI_SUBREQUESTS,
    );
    const output = segments.map((s) => s.text);
    const translatableIndices: number[] = [];

    for (let i = 0; i < segments.length; i += 1) {
      if (segments[i].translatable) {
        translatableIndices.push(i);
      }
    }

    // Translate sentences in bounded concurrent batches to keep latency low
    for (
      let start = 0;
      start < translatableIndices.length;
      start += TRANSLATION_CONCURRENCY
    ) {
      const batch = translatableIndices.slice(
        start,
        start + TRANSLATION_CONCURRENCY,
      );
      const batchResults = await Promise.all(
        batch.map((segIdx) =>
          this.translateSingleSegment(
            segments[segIdx].text,
            sourceCode,
            targetCode,
          ),
        ),
      );
      for (let j = 0; j < batch.length; j += 1) {
        output[batch[j]] = batchResults[j];
      }
    }

    return output.join("");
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
