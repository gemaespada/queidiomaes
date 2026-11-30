"""Language discovery endpoints (GET /languages/detection, GET /languages/translation)."""

from __future__ import annotations

from fastapi import APIRouter

from queidiomaes.api.dependencies import DetectionServiceDep, TranslationServiceDep
from queidiomaes.schemas.languages import (
    DetectionLanguagesResponse,
    TranslationLanguagesResponse,
)

router = APIRouter(prefix="/languages", tags=["Languages"])


@router.get(
    "/detection",
    response_model=DetectionLanguagesResponse,
    summary="List all languages supported for detection",
    description=(
        "Dynamically queries the installed `langdetect` profiles and returns all "
        "supported language codes along with their ISO 639 human-readable names."
    ),
)
def list_detection_languages(
    detection_service: DetectionServiceDep,
) -> DetectionLanguagesResponse:
    """Return all detectable languages dynamically discovered from langdetect profiles."""
    return detection_service.get_supported_languages()


@router.get(
    "/translation",
    response_model=TranslationLanguagesResponse,
    summary="List available translation languages and installed model pairs",
    description=(
        "Dynamically inspects the locally installed Argos Translate packages and returns "
        "the actually available source languages, target languages, and translation pairs."
    ),
)
def list_translation_languages(
    translation_service: TranslationServiceDep,
) -> TranslationLanguagesResponse:
    """Return all installed translation language pairs and availability metadata."""
    return translation_service.get_available_translations()
