"""Dependency injection providers for FastAPI routes."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from queidiomaes.core.config import Settings, get_settings
from queidiomaes.services.detection import LanguageDetectionService
from queidiomaes.services.translation.argos_engine import ArgosTranslationEngine
from queidiomaes.services.translation.base import TranslationEngine
from queidiomaes.services.translation.service import TranslationService


@lru_cache(maxsize=1)
def get_detection_service() -> LanguageDetectionService:
    """Return a singleton instance of LanguageDetectionService."""
    return LanguageDetectionService(settings=get_settings())


@lru_cache(maxsize=1)
def get_translation_engine() -> TranslationEngine:
    """Return a singleton instance of the configured TranslationEngine."""
    return ArgosTranslationEngine()


@lru_cache(maxsize=1)
def get_translation_service() -> TranslationService:
    """Return a singleton instance of TranslationService."""
    return TranslationService(
        settings=get_settings(),
        detection_service=get_detection_service(),
        engine=get_translation_engine(),
    )


SettingsDep = Annotated[Settings, Depends(get_settings)]
DetectionServiceDep = Annotated[LanguageDetectionService, Depends(get_detection_service)]
TranslationServiceDep = Annotated[TranslationService, Depends(get_translation_service)]
