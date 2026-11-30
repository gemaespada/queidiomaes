"""Pydantic request and response schemas for POST /translate."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from queidiomaes.schemas.common import LanguageInfo, WarningInfo


class TranslateRequest(BaseModel):
    """Request payload for POST /translate."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(
        ...,
        description="Original text to translate.",
        examples=["Buenos días, bienvenido a nuestra aplicación."],
    )
    target_language: str = Field(
        ...,
        description="Target language code to translate the text into (e.g., 'en', 'fr', 'de').",
        examples=["fr"],
    )
    source_language: str | None = Field(
        default=None,
        description=(
            "Optional source language code (e.g., 'es'). "
            "If omitted or null, the source language is detected automatically."
        ),
        examples=["es"],
    )


class TranslateResponse(BaseModel):
    """Response payload for POST /translate."""

    model_config = ConfigDict(frozen=True)

    original_text: str = Field(
        ...,
        description="Original untranslated text exactly as submitted.",
    )
    translated_text: str = Field(
        ...,
        description="Resulting text translated into the target language.",
    )
    source_language: LanguageInfo = Field(
        ...,
        description="Source language metadata (code and full names in Spanish & English).",
    )
    source_language_code: str = Field(
        ...,
        description="Source language code.",
        examples=["es"],
    )
    source_language_name: str = Field(
        ...,
        description="Human-readable name of the source language in Spanish.",
        examples=["Español"],
    )
    source_language_name_en: str = Field(
        ...,
        description="Human-readable name of the source language in English.",
        examples=["Spanish"],
    )
    target_language: LanguageInfo = Field(
        ...,
        description="Target language metadata (code and full names in Spanish & English).",
    )
    target_language_code: str = Field(
        ...,
        description="Target language code.",
        examples=["fr"],
    )
    target_language_name: str = Field(
        ...,
        description="Human-readable name of the target language in Spanish.",
        examples=["Francés"],
    )
    target_language_name_en: str = Field(
        ...,
        description="Human-readable name of the target language in English.",
        examples=["French"],
    )
    source_detected_automatically: bool = Field(
        ...,
        description="True if the source language was automatically detected via langdetect.",
    )
    detection_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Detection confidence when source language was automatically detected.",
    )
    is_direct_translation: bool = Field(
        default=True,
        description="True when a direct 1-hop neural model was used.",
    )
    is_pivot_translation: bool = Field(
        default=False,
        description="True when an intermediate pivot language was used.",
    )
    is_identity_translation: bool = Field(
        default=False,
        description="True when source and target languages resolve to the same language.",
    )
    route_type: Literal["direct", "pivot", "identity"] = Field(
        default="direct",
        description="Translation routing mechanism ('direct', 'pivot', or 'identity').",
    )
    intermediate_languages: list[LanguageInfo] = Field(
        default_factory=list,
        description="Ordered list of intermediate pivot languages used (empty for direct).",
    )
    route_codes: list[str] = Field(
        default_factory=list,
        description="Complete sequence of language codes traversed (e.g., ['es', 'en', 'fr']).",
    )
    steps_count: int = Field(
        default=1,
        ge=0,
        description="Number of neural translation steps executed (1=direct, 2=pivot, 0=identity).",
    )
    engine: str = Field(
        default="argostranslate",
        description="Identifier of the translation engine that produced the result.",
    )
    warnings: list[WarningInfo] = Field(
        default_factory=list,
        description="Warnings produced during source auto-detection or pivot translation.",
    )
    info: str | None = Field(
        default=None,
        description="Relevant contextual summary about how the translation was performed.",
    )
