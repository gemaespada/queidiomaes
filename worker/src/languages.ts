/**
 * Language catalog, code normalization, and bilingual (Spanish / English) name resolution.
 * Uses V8's built-in Intl.DisplayNames (0 KB bundle overhead in Cloudflare Workers)
 * with explicit fallbacks for Fairseq / M2M-100 non-standard codes.
 */

import type { LanguageInfo } from "./types";

/**
 * Exact 100 language codes supported by Meta's M2M-100 1.2B model
 * (FAIRSEQ_LANGUAGE_CODES["m2m100"]) hosted on Cloudflare Workers AI (@cf/meta/m2m100-1.2b).
 */
export const M2M100_LANGUAGE_CODES: readonly string[] = [
  "af",
  "am",
  "ar",
  "ast",
  "az",
  "ba",
  "be",
  "bg",
  "bn",
  "br",
  "bs",
  "ca",
  "ceb",
  "cs",
  "cy",
  "da",
  "de",
  "el",
  "en",
  "es",
  "et",
  "fa",
  "ff",
  "fi",
  "fr",
  "fy",
  "ga",
  "gd",
  "gl",
  "gu",
  "ha",
  "he",
  "hi",
  "hr",
  "ht",
  "hu",
  "hy",
  "id",
  "ig",
  "ilo",
  "is",
  "it",
  "ja",
  "jv",
  "ka",
  "kk",
  "km",
  "kn",
  "ko",
  "lb",
  "lg",
  "ln",
  "lo",
  "lt",
  "lv",
  "mg",
  "mk",
  "ml",
  "mn",
  "mr",
  "ms",
  "my",
  "ne",
  "nl",
  "no",
  "ns",
  "oc",
  "or",
  "pa",
  "pl",
  "ps",
  "pt",
  "ro",
  "ru",
  "sd",
  "si",
  "sk",
  "sl",
  "so",
  "sq",
  "sr",
  "ss",
  "su",
  "sv",
  "sw",
  "ta",
  "th",
  "tl",
  "tn",
  "tr",
  "uk",
  "ur",
  "uz",
  "vi",
  "wo",
  "xh",
  "yi",
  "yo",
  "zh",
  "zu",
] as const;

export const M2M100_LANGUAGE_SET: ReadonlySet<string> = new Set(
  M2M100_LANGUAGE_CODES,
);

/**
 * Normalize regional/legacy language aliases to canonical ISO / M2M-100 codes.
 */
const LANGUAGE_CODE_ALIASES: Readonly<Record<string, string>> = {
  "zh-cn": "zh",
  "zh-tw": "zh",
  "zh-hans": "zh",
  "zh-hant": "zh",
  zt: "zh",
  nb: "no",
  nn: "no",
  pb: "pt",
  "pt-br": "pt",
  "pt-pt": "pt",
  iw: "he",
  in: "id",
  fil: "tl",
  nso: "ns",
};

/**
 * Explicit overrides where Fairseq's code differs from BCP 47 or needs clearer wording.
 */
const EXPLICIT_NAMES: Readonly<Record<string, { es: string; en: string }>> = {
  ns: { es: "Sotho septentrional", en: "Northern Sotho" },
  tl: { es: "Tagalo (Filipino)", en: "Tagalog (Filipino)" },
  zh: { es: "Chino", en: "Chinese" },
  no: { es: "Noruego", en: "Norwegian" },
};

let spanishDisplayNames: Intl.DisplayNames | null = null;
let englishDisplayNames: Intl.DisplayNames | null = null;

function getSpanishDisplay(): Intl.DisplayNames | null {
  if (spanishDisplayNames) {
    return spanishDisplayNames;
  }
  try {
    spanishDisplayNames = new Intl.DisplayNames(["es"], { type: "language" });
  } catch {
    spanishDisplayNames = null;
  }
  return spanishDisplayNames;
}

function getEnglishDisplay(): Intl.DisplayNames | null {
  if (englishDisplayNames) {
    return englishDisplayNames;
  }
  try {
    englishDisplayNames = new Intl.DisplayNames(["en"], { type: "language" });
  } catch {
    englishDisplayNames = null;
  }
  return englishDisplayNames;
}

function capitalizeFirst(value: string): string {
  if (!value) {
    return value;
  }
  return value.charAt(0).toUpperCase() + value.slice(1);
}

/**
 * Normalize a raw language code (trim, lowercase, replace '_' with '-').
 */
export function normalizeLanguageCode(raw: string): string {
  const cleaned = raw.trim().toLowerCase().replace(/_/g, "-");
  return cleaned;
}

/**
 * Map a language code or regional variant (e.g., 'zh-cn', 'pt-br', 'nb') to
 * its canonical M2M-100 translation code if applicable.
 */
export function resolveTranslationCode(raw: string): string {
  const normalized = normalizeLanguageCode(raw);
  if (M2M100_LANGUAGE_SET.has(normalized)) {
    return normalized;
  }
  const alias = LANGUAGE_CODE_ALIASES[normalized];
  if (alias) {
    return alias;
  }
  if (normalized.includes("-")) {
    const base = normalized.split("-")[0];
    if (M2M100_LANGUAGE_SET.has(base)) {
      return base;
    }
    if (LANGUAGE_CODE_ALIASES[base]) {
      return LANGUAGE_CODE_ALIASES[base];
    }
  }
  return normalized;
}

export function isValidLanguageCodeFormat(code: string): boolean {
  return /^[a-z]{2,3}(-[a-z0-9]{2,8})?$/i.test(code.trim());
}

export function getLanguageName(code: string): string {
  const normalized = normalizeLanguageCode(code);
  const override = EXPLICIT_NAMES[normalized];
  if (override) {
    return override.es;
  }
  const display = getSpanishDisplay();
  if (display) {
    try {
      const resolved = display.of(normalized);
      if (resolved && resolved.toLowerCase() !== normalized) {
        return capitalizeFirst(resolved);
      }
    } catch {
      // Fallback below
    }
  }
  return normalized.toUpperCase();
}

export function getLanguageNameEn(code: string): string {
  const normalized = normalizeLanguageCode(code);
  const override = EXPLICIT_NAMES[normalized];
  if (override) {
    return override.en;
  }
  const display = getEnglishDisplay();
  if (display) {
    try {
      const resolved = display.of(normalized);
      if (resolved && resolved.toLowerCase() !== normalized) {
        return capitalizeFirst(resolved);
      }
    } catch {
      // Fallback below
    }
  }
  return normalized.toUpperCase();
}

export function toLanguageInfo(code: string): LanguageInfo {
  const normalized = normalizeLanguageCode(code);
  return {
    code: normalized,
    name: getLanguageName(normalized),
    name_en: getLanguageNameEn(normalized),
  };
}
