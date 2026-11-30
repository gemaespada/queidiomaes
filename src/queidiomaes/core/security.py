"""HTTP security middleware for payload size limits and defensive headers."""

from __future__ import annotations

import uuid
from typing import Any

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class _PayloadLimitExceededError(Exception):
    """Internal signal raised when streaming request body exceeds max_body_bytes."""


class SecurityAndLimitMiddleware:
    """Pure ASGI middleware enforcing request payload byte limits and security headers.

    Using a pure ASGI middleware ensures both Content-Length headers and chunked request
    streams are strictly bounded without buffering unbounded payloads into memory.
    """

    def __init__(self, app: ASGIApp, *, max_body_bytes: int = 65536) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        request_id = headers.get("x-request-id") or str(uuid.uuid4())

        # Fast-path check on Content-Length header when present
        content_length_raw = headers.get("content-length")
        if content_length_raw is not None:
            try:
                content_length = int(content_length_raw)
            except ValueError:
                response = self._build_error_response(
                    status_code=400,
                    error_code="INVALID_CONTENT_LENGTH",
                    message="Malformed Content-Length header.",
                    request_id=request_id,
                )
                await response(scope, receive, send)
                return

            if content_length > self.max_body_bytes:
                response = self._build_error_response(
                    status_code=413,
                    error_code="PAYLOAD_TOO_LARGE",
                    message=(
                        f"Request body exceeds the maximum allowed size of "
                        f"{self.max_body_bytes} bytes."
                    ),
                    request_id=request_id,
                    details={"max_bytes": self.max_body_bytes},
                )
                await response(scope, receive, send)
                return

        received_bytes = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                received_bytes += len(body)
                if received_bytes > self.max_body_bytes:
                    raise _PayloadLimitExceededError
            return message

        async def secure_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", []))
                security_headers = [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"cache-control", b"no-store"),
                    (b"x-request-id", request_id.encode("latin-1", errors="ignore")),
                ]
                existing_names = {k.lower() for k, _ in raw_headers}
                for header_name, header_val in security_headers:
                    if header_name not in existing_names:
                        raw_headers.append((header_name, header_val))
                message["headers"] = raw_headers
            await send(message)

        try:
            await self.app(scope, limited_receive, secure_send)
        except _PayloadLimitExceededError:
            if not response_started:
                response = self._build_error_response(
                    status_code=413,
                    error_code="PAYLOAD_TOO_LARGE",
                    message=(
                        f"Request body exceeds the maximum allowed size of "
                        f"{self.max_body_bytes} bytes."
                    ),
                    request_id=request_id,
                    details={"max_bytes": self.max_body_bytes},
                )
                await response(scope, receive, secure_send)

    @staticmethod
    def _build_error_response(
        *,
        status_code: int,
        error_code: str,
        message: str,
        request_id: str,
        details: dict[str, Any] | None = None,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status_code,
            content={
                "error": {
                    "code": error_code,
                    "message": message,
                    "details": details or {},
                }
            },
            headers={
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
                "X-Request-ID": request_id,
            },
        )
