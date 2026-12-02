"""Pydantic request and response schemas for POST /detect."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from queidiomaes.schemas.common import LanguageInfo, WarningInfo

DetectionStatus = Literal["confirmed", "uncertain", "undetermined"]


class DetectRequest(BaseModel):
    """Request payload for POST /detect."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(
        ...,
        description="Text whose predominant language should be detected.",
        examples=["Hola, ¿cómo estás? Este es un texto de prueba en español."],
    )


class DetectedLanguageCandidate(BaseModel):
    """Represents a candidate language identified by langdetect with its probability."""

    model_config = ConfigDict(frozen=True)

    code: str = Field(..., description="Language code.", examples=["es"])
    name: str = Field(
        ..., description="Human-readable language name in Spanish.", examples=["Español"]
    )
    name_en: str = Field(
        ...,
        description="Human-readable language name in English.",
        examples=["Spanish"],
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Calibrated probability score between 0.0 and 1.0.",
        examples=[0.9999],
    )


class DetectResponse(BaseModel):
    """Response payload for POST /detect."""

    model_config = ConfigDict(frozen=True)

    detected_language: LanguageInfo | None = Field(
        default=None,
        description=(
            "Structured object with code and full names (Spanish & English) of the language. "
            "Null when detection_status is 'undetermined'."
        ),
    )
    language_code: str | None = Field(
        default=None,
        description=(
            "ISO/profile code of the predominant detected language, "
            "or null when detection_status is 'undetermined'."
        ),
        examples=["es"],
    )
    language_name: str | None = Field(
        default=None,
        description=(
            "Human-readable name of the predominant detected language in Spanish, "
            "or null when undetermined."
        ),
        examples=["Español"],
    )
    language_name_en: str | None = Field(
        default=None,
        description=(
            "Human-readable name of the predominant detected language in English, "
            "or null when undetermined."
        ),
        examples=["Spanish"],
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "Calibrated confidence score between 0.0 and 1.0, "
            "or null when detection_status is 'undetermined'."
        ),
        examples=[0.9999],
    )
    detection_status: DetectionStatus = Field(
        default="confirmed",
        description=(
            "Three-state reliability classification: "
            "'confirmed' (sufficient linguistic evidence and high confidence), "
            "'uncertain' (probable language identified, but short or moderate confidence), "
            "'undetermined' (text is too short or ambiguous to determine reliably)."
        ),
        examples=["confirmed"],
    )
    status_message: str | None = Field(
        default=None,
        description="Clear user-facing explanation of the detection state when not confirmed.",
    )
    word_count: int = Field(
        default=0,
        ge=0,
        description="Number of alphabetic word tokens detected in the input text.",
    )
    alphabetic_char_count: int = Field(
        default=0,
        ge=0,
        description="Number of alphabetic Unicode characters in the input text.",
    )
    is_reliable: bool = Field(
        ...,
        description=(
            "True only when detection_status is 'confirmed' and no warnings were triggered."
        ),
    )
    candidates: list[DetectedLanguageCandidate] = Field(
        default_factory=list,
        description="Ranked list of candidate languages (empty when undetermined).",
    )
    warnings: list[WarningInfo] = Field(
        default_factory=list,
        description="Structured warnings when the text is short, ambiguous, or low-confidence.",
    )
    warning: str | None = Field(
        default=None,
        description="Combined human-readable warning summary, or None if no warnings exist.",
    )
