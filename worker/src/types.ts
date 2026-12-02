/**
 * Shared TypeScript contracts for the queidiomaes Cloudflare Worker API.
 * Maintains strict parity with frontend/src/types/api.ts and the legacy FastAPI backend.
 */

export interface LanguageInfo {
  code: string;
  name: string;
  name_en: string;
}

export interface WarningInfo {
  code: string;
  message: string;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details: Record<string, unknown>;
}

export interface ApiErrorResponse {
  error: ApiErrorDetail;
}

export interface DetectionComponentHealth {
  status: "operational" | "unavailable";
  available: boolean;
  engine: string;
  supported_languages_count: number;
  deterministic_seed: number;
  message: string;
}

export interface TranslationComponentHealth {
  status: "operational" | "no_models_installed" | "unavailable";
  available: boolean;
  engine_loaded: boolean;
  engine: string;
  installed_models_count: number;
  available_pairs_count: number;
  message: string;
}

export interface HealthResponse {
  status: "healthy" | "degraded" | "unhealthy";
  app_name: string;
  version: string;
  environment: string;
  runtime: "cloudflare-workers" | "cloudflare-pages";
  detection_available: boolean;
  translation_available: boolean;
  components: {
    detection: DetectionComponentHealth;
    translation: TranslationComponentHealth;
  };
}

export interface DetectionLanguagesResponse {
  engine: string;
  total: number;
  languages: LanguageInfo[];
}

export interface TranslationPairInfo {
  source_code: string;
  source_name: string;
  source_name_en: string;
  target_code: string;
  target_name: string;
  target_name_en: string;
  package_version: string | null;
  is_direct: boolean;
  route_type: "direct" | "pivot";
  intermediate_codes: string[];
  intermediate_languages: LanguageInfo[];
  route_codes: string[];
  steps_count: number;
  engine: string;
}

export interface TranslationLanguagesResponse {
  engine: string;
  available_engines: string[];
  available: boolean;
  allow_pivot_translation: boolean;
  all_pairs_direct: boolean;
  installed_models_count: number;
  translatable_languages_count: number;
  direct_pairs_count: number;
  pivot_pairs_count: number;
  total_pairs_count: number;
  languages: LanguageInfo[];
  source_languages: LanguageInfo[];
  target_languages: LanguageInfo[];
  direct_pairs: TranslationPairInfo[];
  pivot_pairs: TranslationPairInfo[];
  pairs: TranslationPairInfo[];
  message: string | null;
}

export interface DetectedLanguageCandidate {
  code: string;
  name: string;
  name_en: string;
  confidence: number;
}

export type DetectionStatus = "confirmed" | "uncertain" | "undetermined";

export interface DetectRequest {
  text: string;
}

export interface DetectResponse {
  detected_language: LanguageInfo | null;
  language_code: string | null;
  language_name: string | null;
  language_name_en: string | null;
  confidence: number | null;
  detection_status: DetectionStatus;
  status_message: string | null;
  word_count: number;
  alphabetic_char_count: number;
  is_reliable: boolean;
  candidates: DetectedLanguageCandidate[];
  warnings: WarningInfo[];
  warning: string | null;
}

export interface TranslateRequest {
  text: string;
  target_language: string;
  source_language?: string | null;
}

export interface TranslateResponse {
  original_text: string;
  translated_text: string;
  source_language: LanguageInfo;
  source_language_code: string;
  source_language_name: string;
  source_language_name_en: string;
  target_language: LanguageInfo;
  target_language_code: string;
  target_language_name: string;
  target_language_name_en: string;
  source_detected_automatically: boolean;
  detection_confidence: number | null;
  is_direct_translation: boolean;
  is_pivot_translation: boolean;
  is_identity_translation: boolean;
  route_type: "direct" | "pivot" | "identity";
  intermediate_languages: LanguageInfo[];
  route_codes: string[];
  steps_count: number;
  engine: string;
  warnings: WarningInfo[];
  info: string | null;
}

export interface WorkersAiBinding {
  run(
    model: string,
    inputs: {
      text: string;
      source_lang?: string;
      target_lang: string;
    },
  ): Promise<{ translated_text?: string } | Record<string, unknown>>;
}

export interface WorkerEnv {
  AI?: WorkersAiBinding;
  ASSETS?: Fetcher;
  APP_NAME?: string;
  APP_VERSION?: string;
  APP_ENV?: string;
  APP_RUNTIME?: string;
  MIN_TEXT_LENGTH?: string;
  MAX_TEXT_LENGTH?: string;
  MAX_REQUEST_BODY_BYTES?: string;
  SHORT_TEXT_WARNING_THRESHOLD?: string;
  MIN_CHARS_FOR_DETECTION?: string;
  MIN_CHARS_SINGLE_WORD_DETECTION?: string;
  MIN_WORDS_FOR_DETECTION?: string;
  MIN_WORDS_FOR_CONFIRMED_DETECTION?: string;
  UNDETERMINED_CONFIDENCE_THRESHOLD?: string;
  LOW_CONFIDENCE_THRESHOLD?: string;
  AMBIGUITY_GAP_THRESHOLD?: string;
  CORS_ALLOWED_ORIGINS?: string;
}
