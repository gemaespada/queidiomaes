/**
 * Dynamic language catalog merging and route inspection helpers.
 * Strictly relies on the dynamic catalogs returned by GET /languages/detection
 * and GET /languages/translation without inventing routes on the client.
 */

import type {
  LanguageInfo,
  TranslateResponse,
  TranslationLanguagesResponse,
  TranslationPairInfo,
} from "../types/api";

const CODE_EQUIVALENTS: Record<string, readonly string[]> = {
  "zh-cn": ["zh-cn", "zh"],
  zh: ["zh", "zh-cn"],
  "zh-tw": ["zh-tw", "zt", "zh"],
  zt: ["zt", "zh-tw", "zh"],
  no: ["no", "nb"],
  nb: ["nb", "no"],
  pt: ["pt", "pb"],
  pb: ["pb", "pt"],
};

export function getCandidateCodes(code: string | null | undefined): string[] {
  if (!code) {
    return [];
  }
  const normalized = code.trim().toLowerCase();
  if (!normalized) {
    return [];
  }
  if (CODE_EQUIVALENTS[normalized]) {
    return [...CODE_EQUIVALENTS[normalized]];
  }
  if (normalized.includes("-")) {
    const base = normalized.split("-")[0];
    return [normalized, base];
  }
  return [normalized];
}

export function areCodesEquivalent(
  codeA: string | null | undefined,
  codeB: string | null | undefined,
): boolean {
  if (!codeA || !codeB) {
    return false;
  }
  const normA = codeA.trim().toLowerCase();
  const normB = codeB.trim().toLowerCase();
  if (normA === normB) {
    return true;
  }
  const candidatesA = getCandidateCodes(normA);
  return candidatesA.includes(normB);
}

export type TargetAvailabilityKind =
  | "direct"
  | "pivot"
  | "translatable"
  | "detection_only";

export interface TargetLanguageOption {
  code: string;
  name: string;
  name_en: string;
  availability: TargetAvailabilityKind;
  disabled: boolean;
  pairInfo: TranslationPairInfo | null;
}

export interface SourceLanguageOption {
  code: string;
  name: string;
  name_en: string;
  canTranslateFrom: boolean;
}

/**
 * Find the backend-reported TranslationPairInfo for (sourceCode -> targetCode).
 */
export function findBackendPair(
  sourceCode: string | null | undefined,
  targetCode: string | null | undefined,
  translationCatalog: TranslationLanguagesResponse | null,
): TranslationPairInfo | null {
  if (!sourceCode || !targetCode || !translationCatalog) {
    return null;
  }
  const srcCandidates = getCandidateCodes(sourceCode);
  const tgtCandidates = getCandidateCodes(targetCode);

  for (const src of srcCandidates) {
    for (const tgt of tgtCandidates) {
      const match = translationCatalog.pairs.find(
        (p) => p.source_code === src && p.target_code === tgt,
      );
      if (match) {
        return match;
      }
    }
  }
  return null;
}

/**
 * Build unified source language options from dynamic detection and translation catalogs.
 */
export function buildSourceLanguageOptions(
  detectionLanguages: LanguageInfo[],
  translationCatalog: TranslationLanguagesResponse | null,
): SourceLanguageOption[] {
  const translatableSources = new Set<string>(
    (translationCatalog?.source_languages ?? []).map((l) => l.code.toLowerCase()),
  );

  const map = new Map<string, SourceLanguageOption>();

  for (const lang of translationCatalog?.source_languages ?? []) {
    const code = lang.code.toLowerCase();
    map.set(code, {
      code,
      name: lang.name,
      name_en: lang.name_en,
      canTranslateFrom: true,
    });
  }

  for (const lang of detectionLanguages) {
    const code = lang.code.toLowerCase();
    if (map.has(code)) {
      continue;
    }
    const candidates = getCandidateCodes(code);
    const hasEquivalentSource = candidates.some((c) => translatableSources.has(c));
    // Avoid duplicate entry when 'zh-cn' and 'zh' both exist unless distinct
    if (code === "zh-cn" && map.has("zh")) {
      continue;
    }
    map.set(code, {
      code,
      name: lang.name,
      name_en: lang.name_en,
      canTranslateFrom: hasEquivalentSource,
    });
  }

  return Array.from(map.values()).sort((a, b) =>
    a.name.localeCompare(b.name, "es"),
  );
}

/**
 * Build target language options distinguishing direct pairs, pivot pairs,
 * and detection-only languages (which are disabled as translation targets).
 */
export function buildTargetLanguageOptions(
  detectionLanguages: LanguageInfo[],
  translationCatalog: TranslationLanguagesResponse | null,
  activeSourceCode: string | null,
): TargetLanguageOption[] {
  const translatableTargetMap = new Map<string, LanguageInfo>();
  for (const tgt of translationCatalog?.target_languages ?? []) {
    translatableTargetMap.set(tgt.code.toLowerCase(), tgt);
  }

  const optionsMap = new Map<string, TargetLanguageOption>();

  // 1. Add all genuinely translatable target languages from backend
  const isAllPairsDirect = Boolean(translationCatalog?.all_pairs_direct);
  const activeSourceTranslatable = activeSourceCode
    ? getCandidateCodes(activeSourceCode).some((c) =>
        (translationCatalog?.source_languages ?? []).some(
          (s) => s.code.toLowerCase() === c,
        ),
      )
    : false;

  for (const [code, lang] of translatableTargetMap.entries()) {
    const pair = findBackendPair(activeSourceCode, code, translationCatalog);
    let availability: TargetAvailabilityKind = "translatable";
    if (pair) {
      availability = pair.is_direct ? "direct" : "pivot";
    } else if (isAllPairsDirect) {
      if (activeSourceCode && !areCodesEquivalent(activeSourceCode, code)) {
        availability = activeSourceTranslatable ? "direct" : "translatable";
      } else {
        availability = "translatable";
      }
    } else if (
      activeSourceCode &&
      !areCodesEquivalent(activeSourceCode, code) &&
      translationCatalog &&
      translationCatalog.pairs.length > 0
    ) {
      // Source language is known, and no route exists from activeSourceCode to this target
      if (activeSourceTranslatable) {
        availability = "detection_only";
      }
    }

    optionsMap.set(code, {
      code,
      name: lang.name,
      name_en: lang.name_en,
      availability,
      disabled: availability === "detection_only",
      pairInfo: pair,
    });
  }

  // 2. Add remaining detection-only languages as disabled options with clear indication
  for (const detLang of detectionLanguages) {
    const code = detLang.code.toLowerCase();
    const candidates = getCandidateCodes(code);
    if (candidates.some((c) => optionsMap.has(c))) {
      continue;
    }
    optionsMap.set(code, {
      code,
      name: detLang.name,
      name_en: detLang.name_en,
      availability: "detection_only",
      disabled: true,
      pairInfo: null,
    });
  }

  return Array.from(optionsMap.values()).sort((a, b) =>
    a.name.localeCompare(b.name, "es"),
  );
}

/**
 * Format the indirect translation route trail strictly using the backend's
 * TranslateResponse fields (source_language, intermediate_languages, target_language).
 * Returns null for direct or identity translations.
 */
export function formatBackendPivotRoute(
  response: TranslateResponse | null,
): string | null {
  if (!response) {
    return null;
  }
  if (!response.is_pivot_translation || response.route_type !== "pivot") {
    return null;
  }
  const intermediateNames = (response.intermediate_languages ?? []).map(
    (lang) => lang.name,
  );
  if (intermediateNames.length === 0) {
    return null;
  }
  return [
    response.source_language.name,
    ...intermediateNames,
    response.target_language.name,
  ].join(" → ");
}
