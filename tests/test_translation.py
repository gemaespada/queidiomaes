"""Comprehensive tests for TranslationService and ArgosTranslationEngine."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from queidiomaes.core.config import Settings
from queidiomaes.core.exceptions import (
    InsufficientTextForDetectionError,
    InvalidTextInputError,
    NoTranslationModelsInstalledError,
    TranslationEngineError,
    TranslationPairNotAvailableError,
    UnsupportedLanguageCodeError,
)
from queidiomaes.services.detection import LanguageDetectionService
from queidiomaes.services.translation.argos_engine import ArgosTranslationEngine
from queidiomaes.services.translation.service import TranslationService
from tests.conftest import FakeTranslationEngine


class TestTranslationServiceWithSimulatedEngine:
    """Unit tests for TranslationService using FakeTranslationEngine (explicit test double)."""

    def test_translates_with_explicit_source_and_target_languages(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        engine = FakeTranslationEngine(
            installed_pairs=[("es", "en"), ("en", "fr")],
            dictionary={
                ("es", "en", "Hola mundo"): "Hello world",
            },
        )
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        result = service.translate(
            text="Hola mundo",
            source_language="es",
            target_language="en",
        )
        assert result.original_text == "Hola mundo"
        assert result.translated_text == "Hello world"
        assert result.source_language_code == "es"
        assert result.source_language_name == "Español"
        assert result.source_language_name_en == "Spanish"
        assert result.target_language_code == "en"
        assert result.target_language_name == "Inglés"
        assert result.target_language_name_en == "English"
        assert result.source_detected_automatically is False
        assert result.detection_confidence is None
        assert result.is_direct_translation is True
        assert result.is_pivot_translation is False
        assert result.is_identity_translation is False
        assert result.route_type == "direct"
        assert result.steps_count == 1

    def test_translates_with_automatically_detected_source_language(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        source_text = (
            "Este es un texto suficientemente extenso en español para que el detector "
            "identifique el idioma de origen con alta confianza."
        )
        engine = FakeTranslationEngine(installed_pairs=[("es", "en")])
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        result = service.translate(text=source_text, target_language="en")
        assert result.original_text == source_text
        assert result.translated_text == f"[es->en] {source_text}"
        assert result.source_language_code == "es"
        assert result.source_language_name == "Español"
        assert result.source_language_name_en == "Spanish"
        assert result.target_language_code == "en"
        assert result.target_language_name == "Inglés"
        assert result.target_language_name_en == "English"
        assert result.source_detected_automatically is True
        assert result.detection_confidence is not None
        assert result.detection_confidence > 0.90

    def test_preserves_original_text_exactly_including_surrounding_whitespace(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        raw_text = "  \n  Texto original con espacios y saltos de línea conservados.  \n "
        engine = FakeTranslationEngine(installed_pairs=[("es", "en")])
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        result = service.translate(
            text=raw_text,
            source_language="es",
            target_language="en",
        )
        assert result.original_text == raw_text

    def test_bridges_langdetect_zh_cn_code_to_argos_zh_model(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        chinese_text = "现代软件开发需要模块化的系统架构、全面的自动化测试以及严格的安全机制。"
        engine = FakeTranslationEngine(installed_pairs=[("zh", "en")])
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        result = service.translate(text=chinese_text, target_language="en")
        assert result.source_language_code == "zh-cn"
        assert result.target_language_code == "en"
        assert result.translated_text.startswith("[zh->en]")

    def test_identity_translation_when_source_and_target_match(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        engine = FakeTranslationEngine(installed_pairs=[("es", "en")])
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )
        text = "Este texto ya está escrito en español."
        result = service.translate(text=text, source_language="es", target_language="es")
        assert result.is_identity_translation is True
        assert result.translated_text == text
        assert result.original_text == text

    def test_raises_no_models_installed_error_when_engine_has_zero_models(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        empty_engine = FakeTranslationEngine(installed_pairs=[])
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=empty_engine,
        )

        with pytest.raises(NoTranslationModelsInstalledError) as exc_info:
            service.translate(
                text="Hola, ¿cómo estás?",
                source_language="es",
                target_language="en",
            )
        assert exc_info.value.status_code == 503
        assert exc_info.value.error_code == "NO_TRANSLATION_MODELS_INSTALLED"

    def test_supports_pivot_by_default_and_rejects_when_pivot_disabled(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        # Both es->en and en->fr exist, while es->fr does not exist directly.
        engine = FakeTranslationEngine(installed_pairs=[("es", "en"), ("en", "fr")])

        # 1. With default allow_pivot_translation=True, es->en->fr succeeds as a pivot route
        pivot_service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )
        pivot_res = pivot_service.translate(
            text="Hola, traducción mediante idioma intermedio.",
            source_language="es",
            target_language="fr",
        )
        assert pivot_res.is_pivot_translation is True
        assert pivot_res.is_direct_translation is False
        assert pivot_res.route_type == "pivot"
        assert pivot_res.route_codes == ["es", "en", "fr"]
        assert pivot_res.steps_count == 2
        assert pivot_res.intermediate_languages[0].code == "en"

        # 2. When allow_pivot_translation=False, es->fr is rejected with 422
        no_pivot_settings = test_settings.model_copy(update={"allow_pivot_translation": False})
        strict_service = TranslationService(
            settings=no_pivot_settings,
            detection_service=detection_service,
            engine=engine,
        )
        with pytest.raises(TranslationPairNotAvailableError) as exc_info:
            strict_service.translate(
                text="Hola, este par directo no existe.",
                source_language="es",
                target_language="fr",
            )
        assert exc_info.value.status_code == 422
        assert exc_info.value.error_code == "TRANSLATION_PAIR_NOT_AVAILABLE"
        assert exc_info.value.details["available_targets_for_source"] == ["en"]

    @pytest.mark.parametrize(
        ("src", "tgt", "expected_field"),
        [
            ("es", "zz", "target_language"),
            ("es", "invalid_code_format", "target_language"),
            ("zz", "en", "source_language"),
            ("123", "en", "source_language"),
        ],
    )
    def test_rejects_invalid_or_nonexistent_language_codes(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
        src: str,
        tgt: str,
        expected_field: str,
    ) -> None:
        engine = FakeTranslationEngine(installed_pairs=[("es", "en")])
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        with pytest.raises(UnsupportedLanguageCodeError) as exc_info:
            service.translate(text="Hola mundo", source_language=src, target_language=tgt)
        assert exc_info.value.status_code == 422
        assert exc_info.value.details["field"] == expected_field

    def test_rejects_empty_text_in_translation(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        engine = FakeTranslationEngine(installed_pairs=[("es", "en")])
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        with pytest.raises(InvalidTextInputError):
            service.translate(text="   ", source_language="es", target_language="en")

    def test_rejects_auto_translation_when_source_text_is_undetermined_but_allows_manual_source(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        engine = FakeTranslationEngine(
            installed_pairs=[("en", "es")],
            dictionary={("en", "es", "Hello"): "Hola"},
        )
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        # Auto-detection on "Hello" is undetermined -> must not translate as Finnish/Italian
        with pytest.raises(InsufficientTextForDetectionError) as exc_info:
            service.translate(text="Hello", target_language="es")
        assert exc_info.value.status_code == 422

        # With manual source language selection, translation succeeds cleanly
        result = service.translate(text="Hello", source_language="en", target_language="es")
        assert result.original_text == "Hello"
        assert result.translated_text == "Hola"
        assert result.source_language_code == "en"
        assert result.source_detected_automatically is False

    def test_propagates_controlled_error_when_engine_fails(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        failing_engine = FakeTranslationEngine(
            installed_pairs=[("es", "en")],
            should_fail=True,
        )
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=failing_engine,
        )

        with pytest.raises(TranslationEngineError) as exc_info:
            service.translate(text="Hola mundo", source_language="es", target_language="en")
        assert exc_info.value.status_code == 500
        assert exc_info.value.error_code == "TRANSLATION_ENGINE_ERROR"


class TestArgosTranslationEngineAdapter:
    """Verify ArgosTranslationEngine adapter logic against mocked and real argostranslate state."""

    def test_argos_engine_loads_and_reports_state_safely(self) -> None:
        engine = ArgosTranslationEngine()
        assert engine.engine_name == "argostranslate"
        assert engine.is_engine_loaded() is True
        pairs = engine.get_installed_pairs()
        assert isinstance(pairs, list)

    def test_argos_engine_package_inspection_and_translation_via_mock(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        fake_pkg = SimpleNamespace(
            type="translate",
            from_code="es",
            from_name="Spanish",
            to_code="en",
            to_name="English",
            package_version="1.9",
        )
        mock_translation = MagicMock()
        mock_translation.translate.return_value = "Translated by mocked Argos package"

        mock_en_lang = SimpleNamespace(code="en", name="English")
        mock_es_lang = MagicMock()
        mock_es_lang.code = "es"
        mock_es_lang.name = "Spanish"
        mock_es_lang.get_translation.return_value = mock_translation

        mock_argos_pkg = MagicMock()
        mock_argos_pkg.get_installed_packages.return_value = [fake_pkg]

        mock_argos_tr = MagicMock()
        mock_argos_tr.get_installed_languages.return_value = [mock_es_lang, mock_en_lang]

        engine = ArgosTranslationEngine()
        monkeypatch.setattr(
            engine,
            "_import_argos",
            lambda: (mock_argos_pkg, mock_argos_tr),
        )

        pairs = engine.get_installed_pairs()
        assert len(pairs) == 1
        assert pairs[0].source_code == "es"
        assert pairs[0].target_code == "en"
        assert pairs[0].package_version == "1.9"

        output = engine.translate_text("Hola", "es", "en")
        assert output == "Translated by mocked Argos package"
        mock_translation.translate.assert_called_once_with("Hola")

        with pytest.raises(TranslationPairNotAvailableError):
            engine.translate_text("Hola", "es", "de")
