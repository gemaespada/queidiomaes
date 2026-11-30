"""Shared Pydantic schemas for language metadata, warnings, and error payloads."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class LanguageInfo(BaseModel):
    """Represents a language with its ISO/engine code and full names in Spanish and English."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(
        ...,
        description="Language code (e.g., 'es', 'en', 'zh-cn').",
        examples=["es"],
    )
    name: str = Field(
        ...,
        description="Full human-readable language name in Spanish.",
        examples=["Español"],
    )
    name_en: str = Field(
        ...,
        description="Full human-readable language name in English.",
        examples=["Spanish"],
    )


class WarningInfo(BaseModel):
    """Represents a non-fatal warning regarding input length, ambiguity, or pivot routing."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(
        ...,
        description="Machine-readable warning identifier.",
        examples=["SHORT_TEXT"],
    )
    message: str = Field(
        ...,
        description="Human-readable explanation of the warning.",
        examples=[
            "The input text is very short (8 characters); "
            "language detection accuracy may be reduced."
        ],
    )


class ErrorDetail(BaseModel):
    """Structured error payload inside an ErrorResponse."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(
        ...,
        description="Machine-readable error code.",
        examples=["TRANSLATION_PAIR_NOT_AVAILABLE"],
    )
    message: str = Field(
        ...,
        description="Human-readable, safe error description without internal system details.",
        examples=[
            "Translation from 'es' to 'de' is not available "
            "with the currently installed local models."
        ],
    )
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional structured context about the error.",
    )


class ErrorResponse(BaseModel):
    """Standardized API error response envelope."""

    model_config = ConfigDict(frozen=True)

    error: ErrorDetail = Field(..., description="Structured error information.")
