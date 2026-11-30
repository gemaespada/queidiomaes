"""Pydantic request and response schemas for POST /detect."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from queidiomaes.schemas.common import LanguageInfo, WarningInfo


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
        description="Estimated probability score between 0.0 and 1.0.",
        examples=[0.9999],
    )


class DetectResponse(BaseModel):
    """Response payload for POST /detect."""

    model_config = ConfigDict(frozen=True)

    detected_language: LanguageInfo = Field(
        ...,
        description=(
            "Structured object with code and full names (Spanish & English) of the language."
        ),
    )
    language_code: str = Field(
        ...,
        description="ISO/profile code of the predominant detected language.",
        examples=["es"],
    )
    language_name: str = Field(
        ...,
        description="Human-readable name of the predominant detected language in Spanish.",
        examples=["Español"],
    )
    language_name_en: str = Field(
        ...,
        description="Human-readable name of the predominant detected language in English.",
        examples=["Spanish"],
    )
    confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Probability associated with the predominant language (0.0 to 1.0).",
        examples=[0.9999],
    )
    is_reliable: bool = Field(
        ...,
        description=(
            "True when no short-text, low-confidence, or ambiguity warnings were triggered."
        ),
    )
    candidates: list[DetectedLanguageCandidate] = Field(
        default_factory=list,
        description="Ranked list of candidate languages with their probabilities.",
    )
    warnings: list[WarningInfo] = Field(
        default_factory=list,
        description="Structured warnings when the text is short, ambiguous, or low-confidence.",
    )
    warning: str | None = Field(
        default=None,
        description="Combined human-readable warning summary, or None if no warnings exist.",
    )
