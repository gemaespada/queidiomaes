"""Centralized application configuration using Pydantic Settings."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Any, Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def _parse_str_list(value: Any) -> list[str]:
    """Parse a list of strings from a JSON array string, comma-separated string, or list."""
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        if stripped.startswith("[") and stripped.endswith("]"):
            import json

            parsed = json.loads(stripped)
            if isinstance(parsed, list):
                return [str(item).strip() for item in parsed if str(item).strip()]
        return [part.strip() for part in stripped.split(",") if part.strip()]
    raise ValueError("Expected a list of strings or a comma-separated string.")


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # General application metadata
    app_name: str = Field(default="queidiomaes", min_length=1)
    app_version: str = Field(default="1.0.0", min_length=1)
    app_env: Literal["development", "testing", "staging", "production"] = "development"
    app_debug: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # Server binding
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)

    # Input validation & payload limits
    min_text_length: int = Field(default=1, ge=1, le=1000)
    max_text_length: int = Field(default=10000, ge=10, le=500000)
    max_request_body_bytes: int = Field(default=65536, ge=1024, le=10485760)

    # CORS settings (restricted by default; ready for independent frontend origin)
    cors_allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ]
    )
    cors_allow_credentials: bool = False
    cors_allowed_methods: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["GET", "POST", "OPTIONS"]
    )
    cors_allowed_headers: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["Content-Type", "Accept", "X-Request-ID"]
    )

    # Language detection settings
    langdetect_seed: int = Field(default=0, ge=0)
    short_text_warning_threshold: int = Field(default=20, ge=1, le=500)
    min_chars_for_detection: int = Field(default=8, ge=1, le=100)
    min_chars_single_word_detection: int = Field(default=12, ge=1, le=100)
    min_words_for_detection: int = Field(default=2, ge=1, le=20)
    min_words_for_confirmed_detection: int = Field(default=3, ge=1, le=50)
    undetermined_confidence_threshold: float = Field(default=0.50, ge=0.0, le=1.0)
    low_confidence_threshold: float = Field(default=0.75, ge=0.0, le=1.0)
    ambiguity_gap_threshold: float = Field(default=0.15, ge=0.0, le=1.0)

    # Translation engine & storage budget settings
    allow_pivot_translation: bool = True
    max_translation_hops: int = Field(default=2, ge=1, le=3)
    model_storage_budget_gb: float = Field(default=5.0, ge=0.1, le=100.0)

    @field_validator(
        "cors_allowed_origins",
        "cors_allowed_methods",
        "cors_allowed_headers",
        mode="before",
    )
    @classmethod
    def validate_string_lists(cls, value: Any) -> list[str]:
        """Allow comma-separated or JSON array strings in environment variables."""
        return _parse_str_list(value)

    @model_validator(mode="after")
    def validate_security_and_limits(self) -> Settings:
        """Enforce cross-field invariants and production security constraints."""
        if self.min_text_length > self.max_text_length:
            raise ValueError("min_text_length cannot be greater than max_text_length.")

        if self.app_env == "production":
            if "*" in self.cors_allowed_origins:
                raise ValueError(
                    "Wildcard '*' in CORS_ALLOWED_ORIGINS is forbidden in production environment."
                )
            if self.app_debug:
                raise ValueError("APP_DEBUG cannot be enabled in production environment.")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached instance of application settings."""
    return Settings()
