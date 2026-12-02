"""Language detection service powered by langdetect with 3-state reliability analysis."""

from __future__ import annotations

import os
import re
import threading
import unicodedata
from typing import Any

import langdetect.detector_factory as _df
from langdetect import PROFILES_DIRECTORY, DetectorFactory, LangDetectException, detect_langs

from queidiomaes.core.config import Settings, get_settings
from queidiomaes.core.exceptions import (
    InsufficientTextForDetectionError,
    LanguageDetectionServiceError,
)
from queidiomaes.core.logging import get_logger
from queidiomaes.schemas.common import LanguageInfo, WarningInfo
from queidiomaes.schemas.detection import (
    DetectedLanguageCandidate,
    DetectionStatus,
    DetectResponse,
)
from queidiomaes.schemas.health import DetectionComponentHealth
from queidiomaes.schemas.languages import DetectionLanguagesResponse
from queidiomaes.utils.language_names import get_language_name, get_language_name_en
from queidiomaes.utils.validators import ensure_has_linguistic_characters, validate_text_input

logger = get_logger("services.detection")

# Matches contiguous Unicode alphabetic word tokens (excludes digits and punctuation)
_WORD_TOKEN_RE = re.compile(r"[^\W\d_]+", re.UNICODE)

# Scripts that do not use whitespace between words (higher information density per character)
_NON_SPACE_SCRIPT_KEYWORDS = (
    "CJK",
    "HIRAGANA",
    "KATAKANA",
    "THAI",
    "KHMER",
    "LAO",
    "MYANMAR",
)

# Minimum character thresholds for non-space-delimited scripts (e.g., Chinese, Japanese, Thai)
_NON_SPACE_MIN_CHARS_UNDETERMINED = 4
_NON_SPACE_MIN_CHARS_CONFIRMED = 10

# Number of deterministic seed offsets evaluated to measure classifier stability
_MULTI_SEED_OFFSETS: tuple[int, ...] = (0, 1, 2)


def _is_non_space_delimited_script(text: str) -> bool:
    """Return True if at least half of alphabetic chars belong to a non-space-delimited script."""
    non_space_count = 0
    total_alpha = 0
    for ch in text:
        if ch.isalpha():
            total_alpha += 1
            char_name = unicodedata.name(ch, "")
            if any(keyword in char_name for keyword in _NON_SPACE_SCRIPT_KEYWORDS):
                non_space_count += 1
    return total_alpha > 0 and (non_space_count / total_alpha) >= 0.5


class LanguageDetectionService:
    """Service responsible for deterministic, dynamic language detection using langdetect."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._lock = threading.Lock()
        self._initialized = False
        self._supported_codes: list[str] = []
        self._initialize_factory()

    def _initialize_factory(self) -> None:
        """Initialize langdetect DetectorFactory with a deterministic seed and load profiles."""
        with self._lock:
            try:
                DetectorFactory.seed = self._settings.langdetect_seed
                _df.init_factory()
                factory = getattr(_df, "_factory", None)
                if factory is not None:
                    factory.set_seed(self._settings.langdetect_seed)
                    raw_codes = list(factory.get_lang_list())
                else:
                    raw_codes = self._discover_profiles_from_directory()

                self._supported_codes = sorted(
                    {str(code).strip().lower() for code in raw_codes if code}
                )
                self._initialized = len(self._supported_codes) > 0
                logger.info(
                    "Initialized LanguageDetectionService with %d profiles (seed=%d).",
                    len(self._supported_codes),
                    self._settings.langdetect_seed,
                )
            except Exception as exc:
                self._initialized = False
                self._supported_codes = []
                logger.error("Failed to initialize langdetect factory: %s", exc.__class__.__name__)

    @staticmethod
    def _discover_profiles_from_directory() -> list[str]:
        """Fallback dynamic discovery directly from langdetect's PROFILES_DIRECTORY."""
        if not os.path.isdir(PROFILES_DIRECTORY):
            return []
        codes: list[str] = []
        for entry in os.listdir(PROFILES_DIRECTORY):
            if entry.startswith("."):
                continue
            full_path = os.path.join(PROFILES_DIRECTORY, entry)
            if os.path.isfile(full_path):
                codes.append(entry.strip().lower())
        return sorted(codes)

    def get_supported_codes(self) -> list[str]:
        """Return all language profile codes dynamically discovered in langdetect."""
        if not self._initialized:
            self._initialize_factory()
        return list(self._supported_codes)

    def is_supported_detection_code(self, code: str) -> bool:
        """Return True if the normalized code is among langdetect's installed profiles."""
        normalized = code.strip().lower()
        return normalized in self.get_supported_codes()

    def get_supported_languages(self) -> DetectionLanguagesResponse:
        """Return all detectable languages with their ISO codes and bilingual full names."""
        codes = self.get_supported_codes()
        languages = [
            LanguageInfo(
                code=code,
                name=get_language_name(code),
                name_en=get_language_name_en(code),
            )
            for code in codes
        ]
        return DetectionLanguagesResponse(
            engine="langdetect",
            total=len(languages),
            languages=languages,
        )

    def get_health(self) -> DetectionComponentHealth:
        """Report current health status of the language detection component."""
        codes = self.get_supported_codes()
        is_ready = self._initialized and len(codes) > 0
        if is_ready:
            return DetectionComponentHealth(
                status="operational",
                available=True,
                engine="langdetect",
                supported_languages_count=len(codes),
                deterministic_seed=self._settings.langdetect_seed,
                message=f"Language detection is operational with {len(codes)} language profiles.",
            )
        return DetectionComponentHealth(
            status="unavailable",
            available=False,
            engine="langdetect",
            supported_languages_count=0,
            deterministic_seed=self._settings.langdetect_seed,
            message="Language detection profiles could not be loaded.",
        )

    def _run_multi_seed_detection(
        self,
        cleaned_text: str,
    ) -> tuple[list[tuple[str, float]], bool]:
        """Run langdetect across fixed deterministic seed offsets to gauge stability.

        Returns:
            A tuple `(ranked_probabilities, is_unanimous)` where `ranked_probabilities`
            contains `(language_code, averaged_probability)` sorted descending and
            `is_unanimous` is True when all seed runs agree on the top language.
        """
        base_seed = self._settings.langdetect_seed
        aggregated: dict[str, float] = {}
        top_votes: list[str] = []
        trials = len(_MULTI_SEED_OFFSETS)

        with self._lock:
            factory = getattr(_df, "_factory", None)
            for offset in _MULTI_SEED_OFFSETS:
                seed_value = base_seed + offset
                DetectorFactory.seed = seed_value
                if factory is not None:
                    factory.set_seed(seed_value)
                raw_results = detect_langs(cleaned_text)
                if not raw_results:
                    continue
                first_code = str(raw_results[0].lang).strip().lower()
                top_votes.append(first_code)
                for item in raw_results:
                    code = str(item.lang).strip().lower()
                    aggregated[code] = aggregated.get(code, 0.0) + float(item.prob) / trials

        if not aggregated:
            return [], False

        ranked = sorted(aggregated.items(), key=lambda kv: (-kv[1], kv[0]))
        is_unanimous = len(top_votes) == trials and len(set(top_votes)) == 1
        return ranked, is_unanimous

    def detect_language(self, text: Any) -> DetectResponse:
        """Detect the predominant language of `text` with 3-state reliability assessment.

        States:
            - `confirmed`: Sufficient words/characters, high confidence, stable across seeds.
            - `uncertain`: Probable language identified, but short text or moderate confidence.
              Confidence is calibrated to avoid misleading 100% claims on short inputs.
            - `undetermined`: Too short or too ambiguous to identify reliably; returns null
              language fields and prompts manual language selection.

        Privacy Note:
            The content of `text` is never logged.
        """
        validated_text = validate_text_input(
            text,
            min_length=self._settings.min_text_length,
            max_length=self._settings.max_text_length,
        )
        ensure_has_linguistic_characters(validated_text)

        if not self._initialized:
            self._initialize_factory()
            if not self._initialized:
                raise LanguageDetectionServiceError("Language detection engine is not initialized.")

        # Normalize surrounding whitespace so trailing spaces do not skew boundary n-grams
        cleaned_text = validated_text.strip()
        alpha_count = sum(1 for ch in cleaned_text if ch.isalpha())
        word_count = len(_WORD_TOKEN_RE.findall(cleaned_text))
        is_non_space = _is_non_space_delimited_script(cleaned_text)

        # Short-circuit texts that clearly lack minimum linguistic evidence before trusting n-grams
        too_short_to_determine = (
            alpha_count < _NON_SPACE_MIN_CHARS_UNDETERMINED
            if is_non_space
            else (
                (
                    word_count < self._settings.min_words_for_detection
                    and alpha_count < self._settings.min_chars_single_word_detection
                )
                or alpha_count < self._settings.min_chars_for_detection
            )
        )

        if too_short_to_determine:
            warnings = [
                WarningInfo(
                    code="INSUFFICIENT_TEXT_LENGTH",
                    message=(
                        f"El texto es demasiado corto ({word_count} palabra(s), "
                        f"{alpha_count} caracteres alfabéticos) para determinar el idioma "
                        "con seguridad."
                    ),
                ),
                WarningInfo(
                    code="SHORT_TEXT",
                    message=(
                        f"The input text is too short ({alpha_count} alphabetic characters, "
                        f"{word_count} word(s)); language cannot be reliably determined."
                    ),
                ),
            ]
            return DetectResponse(
                detected_language=None,
                language_code=None,
                language_name=None,
                language_name_en=None,
                confidence=None,
                detection_status="undetermined",
                status_message=(
                    "No se puede determinar con seguridad: el texto es demasiado corto o ambiguo. "
                    "Escribe más contexto o selecciona manualmente el idioma de origen."
                ),
                word_count=word_count,
                alphabetic_char_count=alpha_count,
                is_reliable=False,
                candidates=[],
                warnings=warnings,
                warning=" ".join(w.message for w in warnings),
            )

        try:
            ranked, is_unanimous = self._run_multi_seed_detection(cleaned_text)
        except LangDetectException as exc:
            msg = str(exc)
            if "No features in text" in msg:
                raise InsufficientTextForDetectionError() from exc
            logger.error("LangDetectException during detection: %s", exc.__class__.__name__)
            raise LanguageDetectionServiceError() from exc
        except Exception as exc:
            logger.error("Unexpected error in language detection: %s", exc.__class__.__name__)
            raise LanguageDetectionServiceError() from exc

        if not ranked:
            raise InsufficientTextForDetectionError()

        top_code, raw_top_prob = ranked[0]

        # If statistical certainty is below the undetermined threshold (<50%), do not guess
        if raw_top_prob < self._settings.undetermined_confidence_threshold:
            warnings = [
                WarningInfo(
                    code="AMBIGUOUS_LANGUAGE",
                    message=(
                        "El texto es demasiado ambiguo para determinar el idioma con seguridad "
                        f"(confianza máxima {raw_top_prob:.2f})."
                    ),
                )
            ]
            return DetectResponse(
                detected_language=None,
                language_code=None,
                language_name=None,
                language_name_en=None,
                confidence=None,
                detection_status="undetermined",
                status_message=(
                    "No se puede determinar con seguridad: el texto resulta ambiguo entre varios "
                    "idiomas. Selecciona manualmente el idioma de origen."
                ),
                word_count=word_count,
                alphabetic_char_count=alpha_count,
                is_reliable=False,
                candidates=[],
                warnings=warnings,
                warning=warnings[0].message,
            )

        warnings = self._evaluate_warnings(
            alpha_count=alpha_count,
            word_count=word_count,
            is_non_space=is_non_space,
            top_code=top_code,
            raw_top_prob=raw_top_prob,
            ranked=ranked,
            is_unanimous=is_unanimous,
        )

        detection_status: DetectionStatus = "confirmed" if len(warnings) == 0 else "uncertain"

        # Calibrate confidence so uncertain/short detections never claim 100% certainty
        calibrated_candidates = self._build_calibrated_candidates(
            ranked=ranked,
            detection_status=detection_status,
            alpha_count=alpha_count,
            word_count=word_count,
            is_non_space=is_non_space,
        )
        predominant = calibrated_candidates[0]

        status_message: str | None = None
        if detection_status == "uncertain":
            status_message = (
                f"Detección probable: {predominant.name} ({predominant.name_en}), "
                "pero el texto es breve o presenta incertidumbre. "
                "Puedes confirmar o cambiar el idioma de origen manualmente."
            )

        warning_summary = " ".join(w.message for w in warnings) if warnings else None

        return DetectResponse(
            detected_language=LanguageInfo(
                code=predominant.code,
                name=predominant.name,
                name_en=predominant.name_en,
            ),
            language_code=predominant.code,
            language_name=predominant.name,
            language_name_en=predominant.name_en,
            confidence=predominant.confidence,
            detection_status=detection_status,
            status_message=status_message,
            word_count=word_count,
            alphabetic_char_count=alpha_count,
            is_reliable=detection_status == "confirmed",
            candidates=calibrated_candidates,
            warnings=warnings,
            warning=warning_summary,
        )

    def _build_calibrated_candidates(
        self,
        *,
        ranked: list[tuple[str, float]],
        detection_status: DetectionStatus,
        alpha_count: int,
        word_count: int,
        is_non_space: bool,
    ) -> list[DetectedLanguageCandidate]:
        """Build ranked candidates with length-calibrated confidence when uncertain."""
        cap = 1.0
        if detection_status == "uncertain":
            if is_non_space:
                length_factor = min(1.0, alpha_count / float(_NON_SPACE_MIN_CHARS_CONFIRMED))
            else:
                char_ratio = min(
                    1.0, alpha_count / float(self._settings.short_text_warning_threshold)
                )
                word_ratio = min(
                    1.0, word_count / float(self._settings.min_words_for_confirmed_detection)
                )
                length_factor = 0.5 * char_ratio + 0.5 * word_ratio
            # Never claim > 0.85 confidence when detection_status is uncertain
            cap = round(min(0.85, 0.55 + 0.30 * length_factor), 4)

        candidates: list[DetectedLanguageCandidate] = []
        for idx, (code, raw_prob) in enumerate(ranked):
            clamped = min(max(raw_prob, 0.0), 1.0)
            effective_prob = min(clamped, cap) if idx == 0 else min(clamped, 0.99)
            candidates.append(
                DetectedLanguageCandidate(
                    code=code,
                    name=get_language_name(code),
                    name_en=get_language_name_en(code),
                    confidence=round(effective_prob, 4),
                )
            )
        return candidates

    def _evaluate_warnings(
        self,
        *,
        alpha_count: int,
        word_count: int,
        is_non_space: bool,
        top_code: str,
        raw_top_prob: float,
        ranked: list[tuple[str, float]],
        is_unanimous: bool,
    ) -> list[WarningInfo]:
        """Generate structured warnings for short, low-confidence, unstable, or ambiguous texts."""
        warnings: list[WarningInfo] = []

        is_short = (
            alpha_count < _NON_SPACE_MIN_CHARS_CONFIRMED
            if is_non_space
            else (
                alpha_count < self._settings.short_text_warning_threshold
                or word_count < self._settings.min_words_for_confirmed_detection
            )
        )
        if is_short:
            warnings.append(
                WarningInfo(
                    code="SHORT_TEXT",
                    message=(
                        f"The input text is short ({word_count} word(s), "
                        f"{alpha_count} alphabetic characters); "
                        "language detection on short texts may be less reliable."
                    ),
                )
            )

        if raw_top_prob < self._settings.low_confidence_threshold:
            warnings.append(
                WarningInfo(
                    code="LOW_CONFIDENCE",
                    message=(
                        f"Detection confidence is moderate/low ({raw_top_prob:.2f} < "
                        f"{self._settings.low_confidence_threshold:.2f}); the text may be "
                        "ambiguous or contain multiple languages."
                    ),
                )
            )

        if len(ranked) > 1:
            second_code, second_prob = ranked[1]
            gap = raw_top_prob - second_prob
            if gap < self._settings.ambiguity_gap_threshold:
                warnings.append(
                    WarningInfo(
                        code="AMBIGUOUS_LANGUAGE",
                        message=(
                            f"Close probability between '{top_code}' "
                            f"({raw_top_prob:.2f}) and '{second_code}' ({second_prob:.2f})."
                        ),
                    )
                )

        if not is_unanimous:
            warnings.append(
                WarningInfo(
                    code="UNSTABLE_DETECTION",
                    message=(
                        "Language detection showed variation across classifier trials; "
                        "manual confirmation is recommended."
                    ),
                )
            )

        return warnings
