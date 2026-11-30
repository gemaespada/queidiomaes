"""Pydantic schemas package for queidiomaes API contracts."""

from queidiomaes.schemas.common import ErrorDetail, ErrorResponse, LanguageInfo, WarningInfo
from queidiomaes.schemas.detection import (
    DetectedLanguageCandidate,
    DetectRequest,
    DetectResponse,
)
from queidiomaes.schemas.health import (
    DetectionComponentHealth,
    HealthComponents,
    HealthResponse,
    TranslationComponentHealth,
)
from queidiomaes.schemas.languages import (
    DetectionLanguagesResponse,
    TranslationLanguagesResponse,
    TranslationPairInfo,
)
from queidiomaes.schemas.translation import TranslateRequest, TranslateResponse

__all__ = [
    "DetectRequest",
    "DetectResponse",
    "DetectedLanguageCandidate",
    "DetectionComponentHealth",
    "DetectionLanguagesResponse",
    "ErrorDetail",
    "ErrorResponse",
    "HealthComponents",
    "HealthResponse",
    "LanguageInfo",
    "TranslateRequest",
    "TranslateResponse",
    "TranslationComponentHealth",
    "TranslationLanguagesResponse",
    "TranslationPairInfo",
    "WarningInfo",
]
