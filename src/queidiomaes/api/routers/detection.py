"""Language detection endpoint router (POST /detect)."""

from __future__ import annotations

from fastapi import APIRouter, status

from queidiomaes.api.dependencies import DetectionServiceDep
from queidiomaes.schemas.common import ErrorResponse
from queidiomaes.schemas.detection import DetectRequest, DetectResponse

router = APIRouter(tags=["Detection"])


@router.post(
    "/detect",
    response_model=DetectResponse,
    status_code=status.HTTP_200_OK,
    summary="Detect the predominant language of a text",
    description=(
        "Identifies the predominant language of the provided text using `langdetect` "
        "with a deterministic seed. Returns the language code, human-readable name, "
        "confidence score, ranked candidates, and reliability warnings for short or "
        "ambiguous texts."
    ),
    responses={
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Malformed JSON request.",
        },
        status.HTTP_413_CONTENT_TOO_LARGE: {
            "model": ErrorResponse,
            "description": "Request payload exceeds the maximum allowed byte limit.",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "model": ErrorResponse,
            "description": (
                "Empty text, whitespace-only text, text too long, "
                "or insufficient linguistic features."
            ),
        },
    },
)
def detect_language(
    payload: DetectRequest,
    detection_service: DetectionServiceDep,
) -> DetectResponse:
    """Detect the predominant language of the input text."""
    return detection_service.detect_language(payload.text)
