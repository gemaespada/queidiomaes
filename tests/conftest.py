"""Shared pytest fixtures and test doubles for queidiomaes tests."""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from queidiomaes.api.dependencies import (
    get_detection_service,
    get_translation_engine,
    get_translation_service,
)
from queidiomaes.core.config import Settings, get_settings
from queidiomaes.main import create_app
from queidiomaes.schemas.languages import TranslationPairInfo
from queidiomaes.services.detection import LanguageDetectionService
from queidiomaes.services.translation.base import TranslationEngine
from queidiomaes.services.translation.service import TranslationService
from queidiomaes.utils.language_names import (
    get_language_name,
    get_language_name_en,
    get_translation_code_candidates,
)


class FakeTranslationEngine(TranslationEngine):
    """In-memory deterministic TranslationEngine fake for controlled unit and API testing.

    Note:
        This is an explicit test double used to verify service, routing, and API behavior
        independently of external model downloads.
    """

    def __init__(
        self,
        installed_pairs: list[tuple[str, str]] | None = None,
        *,
        loaded: bool = True,
        should_fail: bool = False,
        fail_on_step: tuple[str, str] | None = None,
        dictionary: dict[tuple[str, str, str], str] | None = None,
    ) -> None:
        self._loaded = loaded
        self._should_fail = should_fail
        self._fail_on_step = fail_on_step
        self._pairs = installed_pairs or []
        self._dictionary = dictionary or {}

    @property
    def engine_name(self) -> str:
        return "argostranslate"

    def is_engine_loaded(self) -> bool:
        return self._loaded

    def get_installed_pairs(self) -> list[TranslationPairInfo]:
        if not self._loaded:
            return []
        result: list[TranslationPairInfo] = []
        for src, tgt in sorted(set(self._pairs)):
            result.append(
                TranslationPairInfo(
                    source_code=src,
                    source_name=get_language_name(src),
                    source_name_en=get_language_name_en(src),
                    target_code=tgt,
                    target_name=get_language_name(tgt),
                    target_name_en=get_language_name_en(tgt),
                    package_version="1.0-test",
                    is_direct=True,
                    route_type="direct",
                    intermediate_codes=[],
                    intermediate_languages=[],
                    route_codes=[src, tgt],
                    steps_count=1,
                    engine=self.engine_name,
                )
            )
        return result

    def has_installed_models(self) -> bool:
        return self._loaded and len(self._pairs) > 0

    def translate_text(
        self,
        text: str,
        source_code: str,
        target_code: str,
        *,
        allow_pivot: bool = False,
        max_hops: int = 2,
    ) -> str:
        from queidiomaes.core.exceptions import (
            NoTranslationModelsInstalledError,
            TranslationEngineError,
            TranslationPairNotAvailableError,
        )

        if self._should_fail:
            raise TranslationEngineError("Simulated translation engine failure.")

        if not self.has_installed_models():
            raise NoTranslationModelsInstalledError()

        route = self.find_best_route(
            source_code,
            target_code,
            allow_pivot=allow_pivot,
            max_hops=max_hops,
        )
        if route is None:
            src_candidates = set(get_translation_code_candidates(source_code))
            avail_targets = sorted({tgt for src, tgt in self._pairs if src in src_candidates})
            all_pairs = [f"{s}->{t}" for s, t in sorted(self._pairs)]
            raise TranslationPairNotAvailableError(
                source_code=source_code,
                target_code=target_code,
                available_targets_for_source=avail_targets,
                installed_pairs=all_pairs,
            )

        current_text = text
        chain = route.route_codes
        for idx in range(len(chain) - 1):
            seg_src = chain[idx]
            seg_tgt = chain[idx + 1]
            if self._fail_on_step == (seg_src, seg_tgt):
                raise TranslationEngineError(
                    f"Simulated failure during translation segment {seg_src}->{seg_tgt}."
                )
            if (seg_src, seg_tgt, current_text) in self._dictionary:
                current_text = self._dictionary[(seg_src, seg_tgt, current_text)]
            else:
                current_text = f"[{seg_src}->{seg_tgt}] {current_text}"

        return current_text


@pytest.fixture()
def test_settings() -> Settings:
    """Return baseline test settings with pivot translation enabled."""
    return Settings(
        app_name="queidiomaes",
        app_version="1.0.0",
        app_env="testing",
        app_debug=False,
        max_text_length=5000,
        min_text_length=1,
        max_request_body_bytes=32768,
        langdetect_seed=0,
        short_text_warning_threshold=20,
        low_confidence_threshold=0.75,
        ambiguity_gap_threshold=0.15,
        allow_pivot_translation=True,
        max_translation_hops=2,
        model_storage_budget_gb=5.0,
    )


@pytest.fixture()
def detection_service(test_settings: Settings) -> LanguageDetectionService:
    """Return a real LanguageDetectionService instance backed by langdetect."""
    return LanguageDetectionService(settings=test_settings)


@pytest.fixture()
def client_no_models(
    test_settings: Settings,
    detection_service: LanguageDetectionService,
) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient configured with an engine that has 0 installed models."""
    empty_engine = FakeTranslationEngine(installed_pairs=[])
    trans_service = TranslationService(
        settings=test_settings,
        detection_service=detection_service,
        engine=empty_engine,
    )
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_detection_service] = lambda: detection_service
    app.dependency_overrides[get_translation_engine] = lambda: empty_engine
    app.dependency_overrides[get_translation_service] = lambda: trans_service

    with TestClient(app) as client:
        yield client


@pytest.fixture()
def client_with_fake_models(
    test_settings: Settings,
    detection_service: LanguageDetectionService,
) -> Generator[TestClient, None, None]:
    """Return a FastAPI TestClient configured with a simulated multi-pair translation engine."""
    fake_engine = FakeTranslationEngine(
        installed_pairs=[
            ("es", "en"),
            ("en", "es"),
            ("en", "fr"),
            ("fr", "en"),
            ("de", "en"),
            ("it", "es"),
            ("pt", "es"),
            ("zh", "en"),
            ("nb", "en"),
        ],
        dictionary={
            (
                "es",
                "en",
                "Hola, este es un texto de prueba para verificar el sistema de traducción.",
            ): "Hello, this is a test text to verify the translation system.",
            (
                "en",
                "fr",
                "Hello, this is a test text to verify the translation system.",
            ): "Bonjour, ceci est un texte de test pour vérifier le système de traduction.",
            (
                "en",
                "es",
                (
                    "Good morning, welcome to our multilingual language "
                    "detection and translation platform."
                ),
            ): (
                "Buenos días, bienvenido a nuestra plataforma multilingüe "
                "de detección y traducción de idiomas."
            ),
            (
                "en",
                "fr",
                "The software architecture separates business logic from the HTTP interface.",
            ): "L'architecture logicielle sépare la logique métier de l'interface HTTP.",
        },
    )
    trans_service = TranslationService(
        settings=test_settings,
        detection_service=detection_service,
        engine=fake_engine,
    )
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_detection_service] = lambda: detection_service
    app.dependency_overrides[get_translation_engine] = lambda: fake_engine
    app.dependency_overrides[get_translation_service] = lambda: trans_service

    with TestClient(app) as client:
        yield client
