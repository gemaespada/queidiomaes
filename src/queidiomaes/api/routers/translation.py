"""Local text translation endpoint router (POST /translate)."""

from __future__ import annotations

from fastapi import APIRouter, status

from queidiomaes.api.dependencies import TranslationServiceDep
from queidiomaes.schemas.common import ErrorResponse
from queidiomaes.schemas.translation import TranslateRequest, TranslateResponse

router = APIRouter(tags=["Translation"])


@router.post(
    "/translate",
    response_model=TranslateResponse,
    status_code=status.HTTP_200_OK,
    summary="Translate text locally into a target language",
    description=(
        "Translates the provided text into `target_language` using locally installed "
        "Argos Translate models. If `source_language` is omitted, the source language "
        "is automatically detected prior to translation."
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
                "Invalid input text, invalid language code, or unsupported translation pair."
            ),
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": (
                "No local translation models are installed or translation engine is unavailable."
            ),
        },
    },
)
def translate_text(
    payload: TranslateRequest,
    translation_service: TranslationServiceDep,
) -> TranslateResponse:
    """Translate text locally from explicit or auto-detected source language to target language."""
    return translation_service.translate(
        text=payload.text,
        target_language=payload.target_language,
        source_language=payload.source_language,
    )
