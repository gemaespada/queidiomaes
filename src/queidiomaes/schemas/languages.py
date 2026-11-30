"""Pydantic schemas for GET /languages/detection and GET /languages/translation."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from queidiomaes.schemas.common import LanguageInfo


class DetectionLanguagesResponse(BaseModel):
    """Response model for GET /languages/detection."""

    model_config = ConfigDict(frozen=True)

    engine: str = Field(
        default="langdetect",
        description="Detection engine providing the language profiles.",
    )
    total: int = Field(
        ...,
        ge=0,
        description="Total number of dynamically discovered detection languages.",
    )
    languages: list[LanguageInfo] = Field(
        ...,
        description="Sorted list of all detectable languages with codes and bilingual names.",
    )


class TranslationPairInfo(BaseModel):
    """Represents an installed or routable translation language pair (direct or pivot)."""

    model_config = ConfigDict(frozen=True)

    source_code: str = Field(..., description="Source language code.", examples=["es"])
    source_name: str = Field(
        ...,
        description="Source language readable name in Spanish.",
        examples=["Español"],
    )
    source_name_en: str = Field(
        default="",
        description="Source language readable name in English.",
        examples=["Spanish"],
    )
    target_code: str = Field(..., description="Target language code.", examples=["fr"])
    target_name: str = Field(
        ...,
        description="Target language readable name in Spanish.",
        examples=["Francés"],
    )
    target_name_en: str = Field(
        default="",
        description="Target language readable name in English.",
        examples=["French"],
    )
    package_version: str | None = Field(
        default=None,
        description="Installed model package version if backed by a single direct package.",
        examples=["1.9"],
    )
    is_direct: bool = Field(
        default=True,
        description="True when backed by a direct source->target model; False when using pivot.",
    )
    route_type: Literal["direct", "pivot"] = Field(
        default="direct",
        description="Type of translation route ('direct' or 'pivot').",
    )
    intermediate_codes: list[str] = Field(
        default_factory=list,
        description="Ordered list of intermediate language codes used in pivot routing.",
        examples=[["en"]],
    )
    intermediate_languages: list[LanguageInfo] = Field(
        default_factory=list,
        description="Full language info objects for any intermediate pivot languages.",
    )
    route_codes: list[str] = Field(
        default_factory=list,
        description="Complete ordered chain of language codes from source to target.",
        examples=[["es", "en", "fr"]],
    )
    steps_count: int = Field(
        default=1,
        ge=1,
        description="Number of neural translation hops (1 for direct, 2 for single-pivot).",
    )
    engine: str = Field(
        default="argostranslate",
        description="Translation engine providing this route.",
    )


class TranslationLanguagesResponse(BaseModel):
    """Response model for GET /languages/translation."""

    model_config = ConfigDict(frozen=True)

    engine: str = Field(
        default="argostranslate",
        description="Primary local translation engine identifier.",
    )
    available_engines: list[str] = Field(
        default_factory=lambda: ["argostranslate"],
        description="List of active local translation engines.",
    )
    available: bool = Field(
        ...,
        description="Whether at least one translation model pair is installed and usable.",
    )
    allow_pivot_translation: bool = Field(
        default=True,
        description="Whether indirect multi-hop pivot translations are enabled.",
    )
    installed_models_count: int = Field(
        ...,
        ge=0,
        description="Number of installed local direct model packages.",
    )
    translatable_languages_count: int = Field(
        default=0,
        ge=0,
        description="Total number of unique languages participating in available translations.",
    )
    direct_pairs_count: int = Field(
        default=0,
        ge=0,
        description="Number of direct (1-hop) translation pairs available.",
    )
    pivot_pairs_count: int = Field(
        default=0,
        ge=0,
        description="Number of indirect (pivot) translation pairs available.",
    )
    total_pairs_count: int = Field(
        default=0,
        ge=0,
        description="Total number of available translation pairs (direct + pivot).",
    )
    languages: list[LanguageInfo] = Field(
        default_factory=list,
        description="All unique languages supported for translation (union of source and target).",
    )
    source_languages: list[LanguageInfo] = Field(
        ...,
        description="Unique source languages supported by installed models.",
    )
    target_languages: list[LanguageInfo] = Field(
        ...,
        description="Unique target languages supported by installed models.",
    )
    direct_pairs: list[TranslationPairInfo] = Field(
        default_factory=list,
        description="Translation pairs backed by a direct 1-hop model package.",
    )
    pivot_pairs: list[TranslationPairInfo] = Field(
        default_factory=list,
        description="Translation pairs enabled via intermediate pivot language routing.",
    )
    pairs: list[TranslationPairInfo] = Field(
        ...,
        description="All translation pairs currently available for offline translation.",
    )
    message: str | None = Field(
        default=None,
        description="Contextual summary of installed models, direct pairs, and pivot pairs.",
    )
