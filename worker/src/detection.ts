/**
 * Edge language detection service powered by `eld/medium` (Efficient Language Detector).
 *
 * Runs 100% inside the Cloudflare Worker V8 isolate (< 1 ms CPU time, zero external calls,
 * zero user text logging) and implements the 3-state reliability contract:
 *   - `confirmed`: sufficient text length + reliable classification.
 *   - `uncertain`: probable language with calibrated confidence (<= 85%), never 100%.
 *   - `undetermined`: too short or ambiguous; returns null language fields and prompts manual choice.
 */

import { eld } from "eld/medium";
import type { WorkerSettings } from "./config";
import {
  EmptyTextError,
  InsufficientTextForDetectionError,
  InvalidInputError,
  TextTooLongError,
} from "./errors";
import {
  getLanguageName,
  getLanguageNameEn,
  normalizeLanguageCode,
  toLanguageInfo,
} from "./languages";
import type {
  DetectedLanguageCandidate,
  DetectionComponentHealth,
  DetectionLanguagesResponse,
  DetectionStatus,
  DetectResponse,
  WarningInfo,
} from "./types";

const WORD_TOKEN_RE = /\p{L}+/gu;
const ANY_LETTER_RE = /\p{L}/u;
const NON_SPACE_SCRIPT_RE =
  /[\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Thai}\p{Script=Khmer}\p{Script=Lao}\p{Script=Myanmar}]/u;

const NON_SPACE_MIN_CHARS_UNDETERMINED = 4;
const NON_SPACE_MIN_CHARS_CONFIRMED = 10;
const MAX_CANDIDATES = 5;

export interface RawDetectionOutput {
  language: string;
  isReliable: boolean;
  scores: Record<string, number>;
}

export interface DetectionBackend {
  readonly engineId: string;
  getSupportedCodes(): string[];
  detect(text: string): RawDetectionOutput;
}

class EldMediumBackend implements DetectionBackend {
  public readonly engineId = "eld-medium";
  private cachedCodes: string[] | null = null;

  public getSupportedCodes(): string[] {
    if (this.cachedCodes) {
      return [...this.cachedCodes];
    }
    const info = eld.info() as { Languages?: Record<string, string> };
    const values = Object.values(info?.Languages ?? {});
    this.cachedCodes = Array.from(
      new Set(
        values
          .map((code) => normalizeLanguageCode(String(code)))
          .filter((code) => code.length > 0),
      ),
    ).sort();
    return [...this.cachedCodes];
  }

  public detect(text: string): RawDetectionOutput {
    const result = eld.detect(text);
    return {
      language: normalizeLanguageCode(result.language ?? ""),
      isReliable: result.isReliable(),
      scores: result.getScores() ?? {},
    };
  }
}

export function validateTextInput(
  rawText: unknown,
  minLength: number,
  maxLength: number,
): string {
  if (typeof rawText !== "string") {
    throw new InvalidInputError("El campo 'text' es obligatorio y debe ser una cadena de texto.");
  }
  const trimmed = rawText.trim();
  if (trimmed.length === 0) {
    throw new EmptyTextError();
  }
  if (rawText.length < minLength) {
    throw new InvalidInputError(
      `El texto debe tener al menos ${minLength} carácter(es).`,
      { min_length: minLength, actual_length: rawText.length },
    );
  }
  if (rawText.length > maxLength) {
    throw new TextTooLongError(maxLength, rawText.length);
  }
  return rawText;
}

export function ensureHasLinguisticCharacters(text: string): void {
  if (!ANY_LETTER_RE.test(text)) {
    throw new InsufficientTextForDetectionError();
  }
}

export function isNonSpaceDelimitedScript(text: string): boolean {
  let totalAlpha = 0;
  let nonSpaceCount = 0;
  for (const ch of text) {
    if (ANY_LETTER_RE.test(ch)) {
      totalAlpha += 1;
      if (NON_SPACE_SCRIPT_RE.test(ch)) {
        nonSpaceCount += 1;
      }
    }
  }
  return totalAlpha > 0 && nonSpaceCount / totalAlpha >= 0.5;
}

export function countLinguisticStats(cleanedText: string): {
  alphaCount: number;
  wordCount: number;
  isNonSpace: boolean;
} {
  const words = cleanedText.match(WORD_TOKEN_RE) ?? [];
  let alphaCount = 0;
  for (const word of words) {
    alphaCount += Array.from(word).length;
  }
  return {
    alphaCount,
    wordCount: words.length,
    isNonSpace: isNonSpaceDelimitedScript(cleanedText),
  };
}

export class LanguageDetectionService {
  private readonly settings: WorkerSettings;
  private readonly backend: DetectionBackend;

  constructor(settings: WorkerSettings, backend?: DetectionBackend) {
    this.settings = settings;
    this.backend = backend ?? new EldMediumBackend();
  }

  public getSupportedCodes(): string[] {
    return this.backend.getSupportedCodes();
  }

  public getSupportedLanguages(): DetectionLanguagesResponse {
    const codes = this.getSupportedCodes();
    const languages = codes.map((code) => toLanguageInfo(code));
    return {
      engine: this.backend.engineId,
      total: languages.length,
      languages,
    };
  }

  public getHealth(): DetectionComponentHealth {
    const codes = this.getSupportedCodes();
    const available = codes.length > 0;
    return {
      status: available ? "operational" : "unavailable",
      available,
      engine: this.backend.engineId,
      supported_languages_count: codes.length,
      deterministic_seed: 0,
      message: available
        ? `Edge language detection is operational with ${codes.length} language profiles.`
        : "Language detection engine failed to load.",
    };
  }

  public detectLanguage(rawText: unknown): DetectResponse {
    const validated = validateTextInput(
      rawText,
      this.settings.minTextLength,
      this.settings.maxTextLength,
    );
    ensureHasLinguisticCharacters(validated);

    const cleanedText = validated.trim();
    const { alphaCount, wordCount, isNonSpace } = countLinguisticStats(cleanedText);

    // 1. Short-circuit texts that clearly lack minimum linguistic evidence
    const tooShortToDetermine = isNonSpace
      ? alphaCount < NON_SPACE_MIN_CHARS_UNDETERMINED
      : (wordCount < this.settings.minWordsForDetection &&
          alphaCount < this.settings.minCharsSingleWordDetection) ||
        alphaCount < this.settings.minCharsForDetection;

    if (tooShortToDetermine) {
      const warnings: WarningInfo[] = [
        {
          code: "INSUFFICIENT_TEXT_LENGTH",
          message: `El texto es demasiado corto (${wordCount} palabra(s), ${alphaCount} caracteres alfabéticos) para determinar el idioma con seguridad.`,
        },
        {
          code: "SHORT_TEXT",
          message: `The input text is too short (${alphaCount} alphabetic characters, ${wordCount} word(s)); language cannot be reliably determined.`,
        },
      ];
      return {
        detected_language: null,
        language_code: null,
        language_name: null,
        language_name_en: null,
        confidence: null,
        detection_status: "undetermined",
        status_message:
          "No se puede determinar con seguridad: el texto es demasiado corto o ambiguo. Escribe más contexto o selecciona manualmente el idioma de origen.",
        word_count: wordCount,
        alphabetic_char_count: alphaCount,
        is_reliable: false,
        candidates: [],
        warnings,
        warning: warnings.map((w) => w.message).join(" "),
      };
    }

    // 2. Run deterministic edge n-gram detection
    const raw = this.backend.detect(cleanedText);
    const ranked = Object.entries(raw.scores)
      .map(
        ([code, score]): [string, number] => [
          normalizeLanguageCode(code),
          Number(score),
        ],
      )
      .filter(([code, score]) => code.length > 0 && Number.isFinite(score) && score > 0)
      .sort((a, b) => (b[1] !== a[1] ? b[1] - a[1] : a[0].localeCompare(b[0])));

    if (ranked.length === 0 || !raw.language) {
      const warnings: WarningInfo[] = [
        {
          code: "AMBIGUOUS_LANGUAGE",
          message:
            "El motor no obtuvo suficientes rasgos lingüísticos distintivos para identificar el idioma.",
        },
      ];
      return {
        detected_language: null,
        language_code: null,
        language_name: null,
        language_name_en: null,
        confidence: null,
        detection_status: "undetermined",
        status_message:
          "No se puede determinar con seguridad: el texto resulta demasiado corto o ambiguo. Selecciona manualmente el idioma de origen.",
        word_count: wordCount,
        alphabetic_char_count: alphaCount,
        is_reliable: false,
        candidates: [],
        warnings,
        warning: warnings[0].message,
      };
    }

    const [topCode, rawTopScore] = ranked[0];
    const isShortForConfirmation = isNonSpace
      ? alphaCount < NON_SPACE_MIN_CHARS_CONFIRMED
      : alphaCount < this.settings.shortTextWarningThreshold ||
        wordCount < this.settings.minWordsForConfirmedDetection;

    // 3. Refuse to guess if statistical confidence is below floor OR both unreliable and very short
    const unreliableAndVeryShort =
      !raw.isReliable && isShortForConfirmation && rawTopScore < 0.72;
    if (
      rawTopScore < this.settings.undeterminedConfidenceThreshold ||
      unreliableAndVeryShort
    ) {
      const warnings: WarningInfo[] = [
        {
          code: "AMBIGUOUS_LANGUAGE",
          message: `El texto es demasiado ambiguo para determinar el idioma con seguridad (puntuación máxima ${rawTopScore.toFixed(2)}).`,
        },
      ];
      return {
        detected_language: null,
        language_code: null,
        language_name: null,
        language_name_en: null,
        confidence: null,
        detection_status: "undetermined",
        status_message:
          "No se puede determinar con seguridad: el texto resulta ambiguo entre varios idiomas. Selecciona manualmente el idioma de origen.",
        word_count: wordCount,
        alphabetic_char_count: alphaCount,
        is_reliable: false,
        candidates: [],
        warnings,
        warning: warnings[0].message,
      };
    }

    // 4. Evaluate structured warnings to separate `confirmed` vs `uncertain`
    const warnings: WarningInfo[] = [];

    if (isShortForConfirmation) {
      warnings.push({
        code: "SHORT_TEXT",
        message: `The input text is short (${wordCount} word(s), ${alphaCount} alphabetic characters); language detection on short texts may be less reliable.`,
      });
    }

    if (!raw.isReliable || rawTopScore < this.settings.lowConfidenceThreshold) {
      warnings.push({
        code: "LOW_CONFIDENCE",
        message: `Detection confidence is moderate/low (${rawTopScore.toFixed(2)}); the text may be ambiguous or contain multiple languages.`,
      });
    }

    if (ranked.length > 1) {
      const [secondCode, secondScore] = ranked[1];
      const gap = rawTopScore - secondScore;
      // On ELD's hyperbolic scale, when isReliable() is false and gap is tight, flag ambiguity
      if (!raw.isReliable && gap < 0.05) {
        warnings.push({
          code: "AMBIGUOUS_LANGUAGE",
          message: `Close score between '${topCode}' (${rawTopScore.toFixed(2)}) and '${secondCode}' (${secondScore.toFixed(2)}).`,
        });
      }
    }

    const detectionStatus: DetectionStatus =
      warnings.length === 0 ? "confirmed" : "uncertain";

    const candidates = this.buildCalibratedCandidates({
      ranked: ranked.slice(0, MAX_CANDIDATES),
      detectionStatus,
      alphaCount,
      wordCount,
      isNonSpace,
      eldReliable: raw.isReliable,
    });
    const predominant = candidates[0];

    const statusMessage =
      detectionStatus === "uncertain"
        ? `Detección probable: ${predominant.name} (${predominant.name_en}), pero el texto es breve o presenta incertidumbre. Puedes confirmar o cambiar el idioma de origen manualmente.`
        : null;

    return {
      detected_language: {
        code: predominant.code,
        name: predominant.name,
        name_en: predominant.name_en,
      },
      language_code: predominant.code,
      language_name: predominant.name,
      language_name_en: predominant.name_en,
      confidence: predominant.confidence,
      detection_status: detectionStatus,
      status_message: statusMessage,
      word_count: wordCount,
      alphabetic_char_count: alphaCount,
      is_reliable: detectionStatus === "confirmed",
      candidates,
      warnings,
      warning:
        warnings.length > 0 ? warnings.map((w) => w.message).join(" ") : null,
    };
  }

  private buildCalibratedCandidates(params: {
    ranked: Array<[string, number]>;
    detectionStatus: DetectionStatus;
    alphaCount: number;
    wordCount: number;
    isNonSpace: boolean;
    eldReliable: boolean;
  }): DetectedLanguageCandidate[] {
    const {
      ranked,
      detectionStatus,
      alphaCount,
      wordCount,
      isNonSpace,
      eldReliable,
    } = params;

    let cap = 0.98;
    if (detectionStatus === "uncertain") {
      let lengthFactor: number;
      if (isNonSpace) {
        lengthFactor = Math.min(1, alphaCount / NON_SPACE_MIN_CHARS_CONFIRMED);
      } else {
        const charRatio = Math.min(
          1,
          alphaCount / this.settings.shortTextWarningThreshold,
        );
        const wordRatio = Math.min(
          1,
          wordCount / this.settings.minWordsForConfirmedDetection,
        );
        lengthFactor = 0.5 * charRatio + 0.5 * wordRatio;
      }
      // Never claim > 85% confidence when detection_status is uncertain
      cap = Number(Math.min(0.85, 0.55 + 0.3 * lengthFactor).toFixed(4));
    }

    const topRaw = ranked[0]?.[1] ?? 0;

    return ranked.map(([code, rawScore], index) => {
      const clamped = Math.min(Math.max(rawScore, 0), 1);
      let calibrated: number;

      if (index === 0) {
        if (detectionStatus === "confirmed" && eldReliable) {
          // Calibrate ELD's compressed hyperbolic score (~0.78-0.88) into intuitive 0.86-0.98 range
          const boosted = clamped + 0.08;
          calibrated = Math.min(cap, Math.max(clamped, boosted));
        } else {
          calibrated = Math.min(clamped, cap);
        }
      } else {
        // Keep runner-ups scaled strictly below the predominant candidate
        const ratio = topRaw > 0 ? clamped / topRaw : 0;
        const topEffective =
          detectionStatus === "confirmed" && eldReliable
            ? Math.min(cap, Math.max(topRaw, topRaw + 0.08))
            : Math.min(topRaw, cap);
        calibrated = Math.min(clamped, Math.max(0.01, topEffective * ratio * 0.95));
      }

      return {
        code,
        name: getLanguageName(code),
        name_en: getLanguageNameEn(code),
        confidence: Number(calibrated.toFixed(4)),
      };
    });
  }
}
