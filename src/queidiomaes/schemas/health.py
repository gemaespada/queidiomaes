"""Pydantic schemas for the /health endpoint."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DetectionComponentHealth(BaseModel):
    """Health and readiness details for the language detection subsystem."""

    model_config = ConfigDict(frozen=True)

    status: Literal["operational", "unavailable"] = Field(
        ...,
        description="Operational status of the detection component.",
    )
    available: bool = Field(
        ...,
        description="Whether language detection is ready to process requests.",
    )
    engine: str = Field(
        default="langdetect",
        description="Underlying detection library identifier.",
    )
    supported_languages_count: int = Field(
        ...,
        ge=0,
        description="Number of dynamically discovered language profiles.",
    )
    deterministic_seed: int = Field(
        ...,
        description="Configured deterministic seed for reproducible detection.",
    )
    message: str = Field(
        ...,
        description="Human-readable summary of detection readiness.",
    )


class TranslationComponentHealth(BaseModel):
    """Health and readiness details for the local translation subsystem."""

    model_config = ConfigDict(frozen=True)

    status: Literal["operational", "no_models_installed", "unavailable"] = Field(
        ...,
        description="Operational status of the translation component.",
    )
    available: bool = Field(
        ...,
        description=(
            "True when the engine is loaded and at least one translation model is installed."
        ),
    )
    engine_loaded: bool = Field(
        ...,
        description="True when the translation library is importable and initialized.",
    )
    engine: str = Field(
        default="argostranslate",
        description="Underlying local translation engine identifier.",
    )
    installed_models_count: int = Field(
        ...,
        ge=0,
        description="Number of locally installed translation model packages.",
    )
    available_pairs_count: int = Field(
        ...,
        ge=0,
        description="Number of supported translation language pairs currently active.",
    )
    message: str = Field(
        ...,
        description="Human-readable summary of translation readiness.",
    )


class HealthComponents(BaseModel):
    """Container for individual backend component statuses."""

    model_config = ConfigDict(frozen=True)

    detection: DetectionComponentHealth
    translation: TranslationComponentHealth


class HealthResponse(BaseModel):
    """Response model for GET /health."""

    model_config = ConfigDict(frozen=True)

    status: Literal["healthy", "degraded", "unhealthy"] = Field(
        ...,
        description=(
            "Overall backend status. 'healthy' when both detection and translation "
            "have models ready; 'degraded' when detection is operational but no "
            "translation models are installed; 'unhealthy' if core detection fails."
        ),
    )
    app_name: str = Field(..., description="Application name.")
    version: str = Field(..., description="Application version.")
    environment: str = Field(..., description="Active deployment environment.")
    detection_available: bool = Field(
        ...,
        description="Quick indicator of whether language detection is operational.",
    )
    translation_available: bool = Field(
        ...,
        description=(
            "Quick indicator of whether local translation is operational with installed models."
        ),
    )
    components: HealthComponents = Field(
        ...,
        description="Detailed status breakdown per component.",
    )
