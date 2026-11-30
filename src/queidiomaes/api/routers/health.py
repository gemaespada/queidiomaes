"""Health check endpoint router (GET /health)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter

from queidiomaes.api.dependencies import (
    DetectionServiceDep,
    SettingsDep,
    TranslationServiceDep,
)
from queidiomaes.schemas.health import HealthComponents, HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Inspect backend health and subsystem availability",
    description=(
        "Checks the operational status of the backend and explicitly differentiates "
        "between language detection readiness (`langdetect`) and local translation "
        "model readiness (`argostranslate`)."
    ),
)
def get_health(
    settings: SettingsDep,
    detection_service: DetectionServiceDep,
    translation_service: TranslationServiceDep,
) -> HealthResponse:
    """Return structured health information for detection and translation subsystems."""
    detection_health = detection_service.get_health()
    translation_health = translation_service.get_health()

    overall_status: Literal["healthy", "degraded", "unhealthy"]
    if not detection_health.available:
        overall_status = "unhealthy"
    elif not translation_health.available:
        overall_status = "degraded"
    else:
        overall_status = "healthy"

    return HealthResponse(
        status=overall_status,
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        detection_available=detection_health.available,
        translation_available=translation_health.available,
        components=HealthComponents(
            detection=detection_health,
            translation=translation_health,
        ),
    )
