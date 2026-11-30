"""FastAPI application factory and ASGI entry point for queidiomaes."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from queidiomaes.api.dependencies import get_detection_service, get_translation_service
from queidiomaes.api.error_handlers import register_exception_handlers
from queidiomaes.api.routers import detection, health, languages, translation
from queidiomaes.core.config import Settings, get_settings
from queidiomaes.core.logging import configure_logging
from queidiomaes.core.security import SecurityAndLimitMiddleware


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = custom_settings or get_settings()
    logger = configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "Starting %s v%s (env=%s)",
            settings.app_name,
            settings.app_version,
            settings.app_env,
        )
        # Warm up detection service profiles on startup
        det_service = get_detection_service()
        trans_service = get_translation_service()
        det_health = det_service.get_health()
        trans_health = trans_service.get_health()
        logger.info(
            "Startup readiness: detection_languages=%d translation_models=%d",
            det_health.supported_languages_count,
            trans_health.installed_models_count,
        )
        yield
        logger.info("Shutting down %s.", settings.app_name)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Production-grade REST API for automatic language detection (`langdetect`) "
            "and local open-source multilingual translation (`argostranslate`)."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Register CORS middleware with explicit allowed origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allowed_methods,
        allow_headers=settings.cors_allowed_headers,
    )

    # Register payload size limiting and defensive security headers middleware
    app.add_middleware(
        SecurityAndLimitMiddleware,
        max_body_bytes=settings.max_request_body_bytes,
    )

    # Register centralized exception handlers
    register_exception_handlers(app)

    # Include API routers
    app.include_router(health.router)
    app.include_router(languages.router)
    app.include_router(detection.router)
    app.include_router(translation.router)

    return app


app = create_app()
