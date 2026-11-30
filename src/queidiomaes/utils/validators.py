"""Input validation helpers for text payloads and language codes."""

from __future__ import annotations

import re
from typing import Any

from queidiomaes.core.exceptions import (
    InsufficientTextForDetectionError,
    InvalidTextInputError,
    UnsupportedLanguageCodeError,
)

# Matches ISO 639-1/639-3 codes optionally followed by a script/region subtag (e.g., 'es', 'zh-cn')
_LANGUAGE_CODE_PATTERN = re.compile(r"^[a-zA-Z]{2,3}(?:-[a-zA-Z]{2,4})?$")


def validate_text_input(
    text: Any,
    *,
    min_length: int = 1,
    max_length: int = 10000,
) -> str:
    """Validate input text without mutating the user's original string.

    Raises:
        InvalidTextInputError: When text is not a string, is empty, contains only whitespace,
            contains null bytes, is shorter than `min_length`, or exceeds `max_length`.
    """
    if not isinstance(text, str):
        raise InvalidTextInputError(
            "The 'text' field must be a valid string.",
            error_code="INVALID_TEXT_TYPE",
        )

    if "\x00" in text:
        raise InvalidTextInputError(
            "The 'text' field must not contain null bytes.",
            error_code="INVALID_TEXT_CHARACTERS",
        )

    if not text:
        raise InvalidTextInputError(
            "The 'text' field cannot be empty.",
            error_code="EMPTY_TEXT",
        )

    stripped = text.strip()
    if not stripped:
        raise InvalidTextInputError(
            "The 'text' field cannot consist solely of whitespace.",
            error_code="WHITESPACE_ONLY_TEXT",
        )

    if len(stripped) < min_length:
        raise InvalidTextInputError(
            f"The provided text must contain at least {min_length} non-whitespace character(s).",
            error_code="TEXT_TOO_SHORT",
            details={"min_length": min_length, "actual_length": len(stripped)},
        )

    if len(text) > max_length:
        raise InvalidTextInputError(
            f"The provided text exceeds the maximum allowed length of {max_length} characters.",
            error_code="TEXT_TOO_LONG",
            details={"max_length": max_length, "actual_length": len(text)},
        )

    return text


def has_linguistic_characters(text: str) -> bool:
    """Return True if the string contains at least one alphabetic Unicode character."""
    return any(char.isalpha() for char in text)


def ensure_has_linguistic_characters(text: str) -> None:
    """Ensure the string contains at least one alphabetic character across any script."""
    if not has_linguistic_characters(text):
        raise InsufficientTextForDetectionError()


def normalize_and_validate_language_code(
    code: Any,
    *,
    field_name: str = "language",
) -> str:
    """Validate the syntactic format of a language code and normalize it to lowercase.

    Raises:
        UnsupportedLanguageCodeError: When the language code is empty, non-string, or malformed.
    """
    if not isinstance(code, str):
        raise UnsupportedLanguageCodeError(
            language_code=str(code),
            message=f"The '{field_name}' field must be a string language code.",
            field=field_name,
        )

    normalized = code.strip().lower()
    if not normalized or not _LANGUAGE_CODE_PATTERN.match(normalized):
        raise UnsupportedLanguageCodeError(
            language_code=code,
            message=(
                f"Invalid language code format '{code}' for '{field_name}'. "
                "Expected an ISO 639 code such as 'es', 'en', or 'zh-cn'."
            ),
            field=field_name,
        )

    return normalized
