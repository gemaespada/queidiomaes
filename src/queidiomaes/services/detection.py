"""Language detection service powered by langdetect with dynamic profile discovery."""

from __future__ import annotations

import os
import threading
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
from queidiomaes.schemas.detection import DetectedLanguageCandidate, DetectResponse
from queidiomaes.schemas.health import DetectionComponentHealth
from queidiomaes.schemas.languages import DetectionLanguagesResponse
from queidiomaes.utils.language_names import get_language_name, get_language_name_en
from queidiomaes.utils.validators import ensure_has_linguistic_characters, validate_text_input

logger = get_logger("services.detection")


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

    def detect_language(self, text: Any) -> DetectResponse:
        """Detect the predominant language of `text` with probability and warning analysis.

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

        try:
            with self._lock:
                DetectorFactory.seed = self._settings.langdetect_seed
                factory = getattr(_df, "_factory", None)
                if factory is not None:
                    factory.set_seed(self._settings.langdetect_seed)
                raw_results = detect_langs(validated_text)
        except LangDetectException as exc:
            msg = str(exc)
            if "No features in text" in msg:
                raise InsufficientTextForDetectionError() from exc
            logger.error("LangDetectException during detection: %s", exc.__class__.__name__)
            raise LanguageDetectionServiceError() from exc
        except Exception as exc:
            logger.error("Unexpected error in language detection: %s", exc.__class__.__name__)
            raise LanguageDetectionServiceError() from exc

        if not raw_results:
            raise InsufficientTextForDetectionError()

        candidates: list[DetectedLanguageCandidate] = []
        for item in raw_results:
            code = str(item.lang).strip().lower()
            prob = round(float(item.prob), 4)
            candidates.append(
                DetectedLanguageCandidate(
                    code=code,
                    name=get_language_name(code),
                    name_en=get_language_name_en(code),
                    confidence=min(max(prob, 0.0), 1.0),
                )
            )

        candidates.sort(key=lambda c: (-c.confidence, c.code))
        predominant = candidates[0]

        warnings = self._evaluate_warnings(validated_text, candidates)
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
            is_reliable=len(warnings) == 0,
            candidates=candidates,
            warnings=warnings,
            warning=warning_summary,
        )

    def _evaluate_warnings(
        self,
        text: str,
        candidates: list[DetectedLanguageCandidate],
    ) -> list[WarningInfo]:
        """Generate structured warnings for short, low-confidence, or ambiguous texts."""
        warnings: list[WarningInfo] = []
        stripped_len = len(text.strip())
        alpha_count = sum(1 for ch in text if ch.isalpha())

        if (
            stripped_len < self._settings.short_text_warning_threshold
            or alpha_count < self._settings.short_text_warning_threshold
        ):
            warnings.append(
                WarningInfo(
                    code="SHORT_TEXT",
                    message=(
                        f"The input text is short ({alpha_count} alphabetic characters); "
                        "language detection on short texts may be less reliable."
                    ),
                )
            )

        top_confidence = candidates[0].confidence
        if top_confidence < self._settings.low_confidence_threshold:
            warnings.append(
                WarningInfo(
                    code="LOW_CONFIDENCE",
                    message=(
                        f"Detection confidence is moderate/low ({top_confidence:.2f} < "
                        f"{self._settings.low_confidence_threshold:.2f}); the text may be "
                        "ambiguous or contain multiple languages."
                    ),
                )
            )

        if len(candidates) > 1:
            second = candidates[1]
            gap = top_confidence - second.confidence
            if gap < self._settings.ambiguity_gap_threshold:
                warnings.append(
                    WarningInfo(
                        code="AMBIGUOUS_LANGUAGE",
                        message=(
                            f"Close probability between '{candidates[0].code}' "
                            f"({top_confidence:.2f}) and '{second.code}' ({second.confidence:.2f})."
                        ),
                    )
                )

        return warnings
