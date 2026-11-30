"""Domain and application exception hierarchy independent of HTTP framework."""

from __future__ import annotations

from typing import Any


class QueIdiomaEsError(Exception):
    """Base exception for all controlled domain and service errors in queidiomaes."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "APPLICATION_ERROR",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}


class InvalidTextInputError(QueIdiomaEsError):
    """Raised when the input text is empty, whitespace-only, too long, or invalid."""

    def __init__(
        self,
        message: str,
        *,
        error_code: str = "INVALID_TEXT_INPUT",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            message,
            error_code=error_code,
            status_code=422,
            details=details,
        )


class PayloadTooLargeError(QueIdiomaEsError):
    """Raised when the raw HTTP payload exceeds the configured maximum byte size."""

    def __init__(
        self,
        message: str = "Request payload exceeds the maximum allowed size.",
        *,
        max_bytes: int | None = None,
    ) -> None:
        details = {"max_bytes": max_bytes} if max_bytes is not None else {}
        super().__init__(
            message,
            error_code="PAYLOAD_TOO_LARGE",
            status_code=413,
            details=details,
        )


class UnsupportedLanguageCodeError(QueIdiomaEsError):
    """Raised when a language code is malformed, non-existent, or unsupported."""

    def __init__(
        self,
        language_code: str,
        message: str | None = None,
        *,
        field: str = "language",
        available_codes: list[str] | None = None,
    ) -> None:
        msg = message or f"Language code '{language_code}' is not valid or not supported."
        details: dict[str, Any] = {
            "field": field,
            "requested_code": language_code,
        }
        if available_codes is not None:
            details["available_codes"] = available_codes
        super().__init__(
            msg,
            error_code="UNSUPPORTED_LANGUAGE_CODE",
            status_code=422,
            details=details,
        )


class InsufficientTextForDetectionError(QueIdiomaEsError):
    """Raised when input text lacks sufficient linguistic features for reliable detection."""

    def __init__(
        self,
        message: str = (
            "The provided text does not contain sufficient linguistic features "
            "(such as letters or words) to detect a language."
        ),
    ) -> None:
        super().__init__(
            message,
            error_code="INSUFFICIENT_LINGUISTIC_FEATURES",
            status_code=422,
        )


class LanguageDetectionServiceError(QueIdiomaEsError):
    """Raised when the underlying language detection engine encounters an unexpected error."""

    def __init__(
        self,
        message: str = "Language detection could not be completed due to an internal engine error.",
    ) -> None:
        super().__init__(
            message,
            error_code="DETECTION_ENGINE_ERROR",
            status_code=500,
        )


class NoTranslationModelsInstalledError(QueIdiomaEsError):
    """Raised when translation is requested but no local translation models are installed."""

    def __init__(
        self,
        message: str = (
            "No local translation models are currently installed. "
            "Install the required Argos Translate language packages before requesting translations."
        ),
    ) -> None:
        super().__init__(
            message,
            error_code="NO_TRANSLATION_MODELS_INSTALLED",
            status_code=503,
            details={
                "help": (
                    "Run 'queidiomaes-models install --from <source> --to <target>' "
                    "to install a model."
                )
            },
        )


class TranslationPairNotAvailableError(QueIdiomaEsError):
    """Raised when the requested (source_language, target_language) pair is not installed."""

    def __init__(
        self,
        source_code: str,
        target_code: str,
        available_targets_for_source: list[str] | None = None,
        installed_pairs: list[str] | None = None,
    ) -> None:
        message = (
            f"Direct translation from '{source_code}' to '{target_code}' is not available "
            "with the currently installed local models."
        )
        details: dict[str, Any] = {
            "source_language": source_code,
            "target_language": target_code,
        }
        if available_targets_for_source is not None:
            details["available_targets_for_source"] = available_targets_for_source
        if installed_pairs is not None:
            details["installed_pairs"] = installed_pairs
        super().__init__(
            message,
            error_code="TRANSLATION_PAIR_NOT_AVAILABLE",
            status_code=422,
            details=details,
        )


class TranslationEngineError(QueIdiomaEsError):
    """Raised when the local translation engine fails during initialization or execution."""

    def __init__(
        self,
        message: str = "Translation failed due to an internal translation engine error.",
        *,
        status_code: int = 500,
    ) -> None:
        super().__init__(
            message,
            error_code="TRANSLATION_ENGINE_ERROR",
            status_code=status_code,
        )
