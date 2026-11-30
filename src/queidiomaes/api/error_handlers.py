"""Centralized FastAPI exception handlers ensuring safe, consistent JSON error responses."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from queidiomaes.core.exceptions import QueIdiomaEsError
from queidiomaes.core.logging import get_logger

logger = get_logger("api.errors")


def _build_json_error(
    *,
    status_code: int,
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> JSONResponse:
    """Construct a standardized ErrorResponse JSON payload."""
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": error_code,
                "message": message,
                "details": details or {},
            }
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register domain, validation, HTTP, and fallback exception handlers on `app`."""

    @app.exception_handler(QueIdiomaEsError)
    async def handle_domain_error(
        _request: Request,
        exc: QueIdiomaEsError,
    ) -> JSONResponse:
        logger.info(
            "Controlled domain error: code=%s status=%d",
            exc.error_code,
            exc.status_code,
        )
        return _build_json_error(
            status_code=exc.status_code,
            error_code=exc.error_code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        sanitized_issues: list[dict[str, str]] = []
        is_json_decode_error = False

        for err in exc.errors():
            err_type = str(err.get("type", "validation_error"))
            loc_parts = [str(part) for part in err.get("loc", ()) if str(part) != "body"]
            field_path = ".".join(loc_parts) if loc_parts else "body"
            msg = str(err.get("msg", "Invalid field value."))

            if "json_invalid" in err_type:
                is_json_decode_error = True

            # Never echo back raw input values ('input') to avoid leaking user text
            sanitized_issues.append(
                {
                    "field": field_path,
                    "type": err_type,
                    "message": msg,
                }
            )

        if is_json_decode_error:
            return _build_json_error(
                status_code=400,
                error_code="MALFORMED_JSON_REQUEST",
                message="The request body is not valid JSON or is malformed.",
                details={"issues": sanitized_issues},
            )

        return _build_json_error(
            status_code=422,
            error_code="REQUEST_VALIDATION_ERROR",
            message="Request payload validation failed.",
            details={"issues": sanitized_issues},
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            404: "RESOURCE_NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            413: "PAYLOAD_TOO_LARGE",
            415: "UNSUPPORTED_MEDIA_TYPE",
            422: "UNPROCESSABLE_ENTITY",
            429: "TOO_MANY_REQUESTS",
            500: "INTERNAL_SERVER_ERROR",
            503: "SERVICE_UNAVAILABLE",
        }
        error_code = code_map.get(exc.status_code, f"HTTP_{exc.status_code}")
        detail_msg = (
            exc.detail if isinstance(exc.detail, str) else "The request could not be processed."
        )
        return _build_json_error(
            status_code=exc.status_code,
            error_code=error_code,
            message=detail_msg,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        _request: Request,
        exc: Exception,
    ) -> JSONResponse:
        # Log only the exception class name without user payloads or internal paths in response
        logger.error("Unhandled internal exception: %s", exc.__class__.__name__)
        return _build_json_error(
            status_code=500,
            error_code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal server error occurred.",
        )
