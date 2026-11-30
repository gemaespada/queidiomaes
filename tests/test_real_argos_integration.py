"""Real end-to-end integration tests with locally installed Argos Translate neural models.

Category B: Real Integration Tests (`@pytest.mark.integration`).
These tests execute against the genuine `ArgosTranslationEngine`, `LanguageDetectionService`,
`TranslationService`, `ModelCatalogService`, `queidiomaes-models` CLI, and FastAPI REST API
endpoints without mocks, verifying both direct (1-hop) and indirect pivot (2-hop) neural
translations across multiple languages and scripts.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from queidiomaes.cli import models as models_cli
from queidiomaes.core.config import Settings
from queidiomaes.core.exceptions import TranslationPairNotAvailableError
from queidiomaes.main import create_app
from queidiomaes.services.detection import LanguageDetectionService
from queidiomaes.services.translation.argos_engine import ArgosTranslationEngine
from queidiomaes.services.translation.service import TranslationService


def _require_real_models(
    engine: ArgosTranslationEngine,
    required_pairs: set[tuple[str, str]],
) -> None:
    """Ensure the specified real Argos model pairs are installed locally, or skip."""
    installed = {(p.source_code, p.target_code) for p in engine.get_installed_pairs()}
    if not required_pairs.issubset(installed):
        missing = required_pairs - installed
        pytest.skip(f"Real Argos models required for integration test are not installed: {missing}")


@pytest.mark.integration
class TestRealArgosEngineAndServiceIntegration:
    """Verify real direct and pivot neural translations through ArgosTranslationEngine."""

    def test_real_argos_initialization_and_expanded_multilingual_discovery(self) -> None:
        engine = ArgosTranslationEngine()
        assert engine.is_engine_loaded() is True
        _require_real_models(engine, {("es", "en"), ("en", "es")})

        assert engine.has_installed_models() is True
        pairs = engine.get_installed_pairs()
        pair_map = {(p.source_code, p.target_code): p for p in pairs}

        assert ("es", "en") in pair_map
        assert ("en", "es") in pair_map
        assert pair_map[("es", "en")].source_name == "Español"
        assert pair_map[("es", "en")].source_name_en == "Spanish"
        assert pair_map[("es", "en")].target_name == "Inglés"
        assert pair_map[("es", "en")].target_name_en == "English"
        assert pair_map[("es", "en")].is_direct is True

        service = TranslationService(engine=engine)
        avail = service.get_available_translations()
        assert avail.available is True
        assert avail.direct_pairs_count == len(pairs)
        if len(pairs) > 2:
            assert avail.pivot_pairs_count > 0
            assert avail.total_pairs_count == avail.direct_pairs_count + avail.pivot_pairs_count

    def test_real_cli_lists_installed_models_with_bilingual_names(
        self,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        engine = ArgosTranslationEngine()
        _require_real_models(engine, {("es", "en"), ("en", "es")})

        exit_code = models_cli.main(["list-installed"])
        assert exit_code == 0
        out = capsys.readouterr().out
        assert "en (Inglés / English) -> es (Español / Spanish)" in out
        assert "es (Español / Spanish) -> en (Inglés / English)" in out

    @pytest.mark.parametrize(
        ("spanish_text", "expected_english_keywords"),
        [
            (
                "Buenos días, bienvenido a nuestra plataforma de detección "
                "de idiomas y traducción local.",
                ("morning", "welcome", "language", "translation"),
            ),
            (
                "¡Hola! ¿Cómo estás hoy? La arquitectura del software "
                "garantiza la privacidad y la seguridad.",
                ("how", "today", "software", "architecture", "privacy", "security"),
            ),
        ],
    )
    def test_real_direct_spanish_to_english_translation(
        self,
        spanish_text: str,
        expected_english_keywords: tuple[str, ...],
    ) -> None:
        engine = ArgosTranslationEngine()
        _require_real_models(engine, {("es", "en")})
        detector = LanguageDetectionService()
        service = TranslationService(detection_service=detector, engine=engine)

        response = service.translate(text=spanish_text, target_language="en")

        assert response.original_text == spanish_text
        assert response.is_direct_translation is True
        assert response.is_pivot_translation is False
        assert response.route_type == "direct"
        assert response.steps_count == 1
        assert response.route_codes == ["es", "en"]
        assert response.intermediate_languages == []
        assert response.source_language_code == "es"
        assert response.source_language_name == "Español"
        assert response.source_language_name_en == "Spanish"
        assert response.target_language_code == "en"
        assert response.target_language_name == "Inglés"
        assert response.target_language_name_en == "English"

        lowered_output = response.translated_text.lower()
        for keyword in expected_english_keywords:
            assert keyword in lowered_output

        output_detection = detector.detect_language(response.translated_text)
        assert output_detection.language_code == "en"

    @pytest.mark.parametrize(
        ("english_text", "expected_spanish_keywords"),
        [
            (
                "Good morning, welcome to our multilingual language detection "
                "and local translation application.",
                ("buenos", "días", "bienvenido", "detección", "traducción"),
            ),
            (
                "Offline neural machine translation protects the privacy of our users because "
                "their confidential files and personal data are processed directly on the local "
                "computer without using the internet.",
                ("traducción", "privacidad", "usuarios", "archivos", "datos", "internet"),
            ),
        ],
    )
    def test_real_direct_english_to_spanish_translation(
        self,
        english_text: str,
        expected_spanish_keywords: tuple[str, ...],
    ) -> None:
        engine = ArgosTranslationEngine()
        _require_real_models(engine, {("en", "es")})
        detector = LanguageDetectionService()
        service = TranslationService(detection_service=detector, engine=engine)

        response = service.translate(text=english_text, target_language="es")

        assert response.original_text == english_text
        assert response.is_direct_translation is True
        assert response.is_pivot_translation is False
        assert response.route_type == "direct"
        assert response.steps_count == 1
        assert response.route_codes == ["en", "es"]
        assert response.source_language_code == "en"
        assert response.target_language_code == "es"

        lowered_output = response.translated_text.lower()
        for keyword in expected_spanish_keywords:
            assert keyword in lowered_output

        output_detection = detector.detect_language(response.translated_text)
        assert output_detection.language_code == "es"

    def test_real_direct_spanish_portuguese_prioritized_over_english_pivot(self) -> None:
        engine = ArgosTranslationEngine()
        _require_real_models(engine, {("es", "pt"), ("pt", "es"), ("es", "en"), ("en", "pt")})
        detector = LanguageDetectionService()
        service = TranslationService(detection_service=detector, engine=engine)

        es_to_pt = service.translate(
            text="Buenos días, el sistema prioriza el modelo directo entre español y portugués.",
            source_language="es",
            target_language="pt",
        )
        assert es_to_pt.is_direct_translation is True
        assert es_to_pt.is_pivot_translation is False
        assert es_to_pt.route_type == "direct"
        assert es_to_pt.steps_count == 1
        assert es_to_pt.route_codes == ["es", "pt"]
        assert es_to_pt.intermediate_languages == []
        assert detector.detect_language(es_to_pt.translated_text).language_code == "pt"

        pt_to_es = service.translate(
            text="Bom dia, o sistema prioriza o modelo direto entre português e espanhol.",
            source_language="pt",
            target_language="es",
        )
        assert pt_to_es.is_direct_translation is True
        assert pt_to_es.route_type == "direct"
        assert pt_to_es.route_codes == ["pt", "es"]
        assert detector.detect_language(pt_to_es.translated_text).language_code == "es"

    @pytest.mark.parametrize(
        ("src_code", "tgt_code", "req_pairs", "sample_text", "expected_tgt_lang"),
        [
            (
                "es",
                "fr",
                {("es", "en"), ("en", "fr")},
                (
                    "Buenos días, la arquitectura del software permite traducir "
                    "al francés mediante un idioma intermedio."
                ),
                "fr",
            ),
            (
                "fr",
                "es",
                {("fr", "en"), ("en", "es")},
                (
                    "Le développement logiciel moderne repose sur une architecture "
                    "modulaire et des tests automatisés."
                ),
                "es",
            ),
            (
                "es",
                "de",
                {("es", "en"), ("en", "de")},
                (
                    "La inteligencia artificial local protege la privacidad "
                    "de los usuarios sin conexión a Internet."
                ),
                "de",
            ),
            (
                "de",
                "es",
                {("de", "en"), ("en", "es")},
                (
                    "Die moderne Softwareentwicklung erfordert eine modulare "
                    "Architektur und höchste Sicherheitsstandards."
                ),
                "es",
            ),
            (
                "it",
                "fr",
                {("it", "en"), ("en", "fr")},
                (
                    "Lo sviluppo del software moderno richiede un'architettura "
                    "modulare e test automatizzati completi."
                ),
                "fr",
            ),
            (
                "ru",
                "es",
                {("ru", "en"), ("en", "es")},
                (
                    "Современная разработка программного обеспечения требует "
                    "модульной архитектуры и высокой безопасности."
                ),
                "es",
            ),
            (
                "zh-cn",
                "es",
                {("zh", "en"), ("en", "es")},
                "现代软件开发需要模块化的系统架构、全面的自动化测试以及严格的安全与隐私保护机制。",
                "es",
            ),
        ],
    )
    def test_real_pivot_translations_across_multiple_languages_and_scripts(
        self,
        src_code: str,
        tgt_code: str,
        req_pairs: set[tuple[str, str]],
        sample_text: str,
        expected_tgt_lang: str,
    ) -> None:
        engine = ArgosTranslationEngine()
        _require_real_models(engine, req_pairs)
        detector = LanguageDetectionService()
        service = TranslationService(detection_service=detector, engine=engine)

        # Omit source_language to test automatic detection + pivot translation end-to-end
        response = service.translate(text=sample_text, target_language=tgt_code)

        assert response.original_text == sample_text
        assert response.source_language_code == src_code
        assert response.target_language_code == tgt_code
        assert response.source_detected_automatically is True
        assert response.is_direct_translation is False
        assert response.is_pivot_translation is True
        assert response.route_type == "pivot"
        assert response.steps_count == 2
        assert len(response.intermediate_languages) == 1
        assert response.intermediate_languages[0].code == "en"
        assert response.intermediate_languages[0].name == "Inglés"
        assert response.intermediate_languages[0].name_en == "English"
        assert any(w.code == "PIVOT_TRANSLATION_USED" for w in response.warnings)

        out_det = detector.detect_language(response.translated_text)
        assert out_det.language_code == expected_tgt_lang

    def test_real_service_rejects_uninstalled_language_pair_gracefully(self) -> None:
        engine = ArgosTranslationEngine()
        _require_real_models(engine, {("es", "en")})
        detector = LanguageDetectionService()
        service = TranslationService(detection_service=detector, engine=engine)

        # 'sw' (Swahili) is not installed, so es -> sw has neither direct nor pivot route
        with pytest.raises(TranslationPairNotAvailableError) as exc_info:
            service.translate(
                text=(
                    "Hola, este texto solicita un idioma de destino cuyo modelo no está instalado."
                ),
                source_language="es",
                target_language="sw",
            )
        assert exc_info.value.status_code == 422
        assert exc_info.value.error_code == "TRANSLATION_PAIR_NOT_AVAILABLE"


@pytest.mark.integration
class TestRealApiEndToEndIntegration:
    """Verify full HTTP REST API flow backed by real installed Argos Translate models."""

    def test_real_api_health_languages_detect_and_direct_plus_pivot_translate_flow(
        self,
        test_settings: Settings,
    ) -> None:
        engine = ArgosTranslationEngine()
        _require_real_models(engine, {("es", "en"), ("en", "es"), ("en", "fr")})

        app = create_app(test_settings)
        with TestClient(app) as client:
            # 1. GET /health reflects operational translation with real installed models
            health_resp = client.get("/health")
            assert health_resp.status_code == 200
            health_data = health_resp.json()
            assert health_data["status"] == "healthy"
            assert health_data["detection_available"] is True
            assert health_data["translation_available"] is True
            assert health_data["components"]["detection"]["supported_languages_count"] == 55
            assert health_data["components"]["translation"]["status"] == "operational"
            assert health_data["components"]["translation"]["installed_models_count"] >= 3

            # 2. GET /languages/translation lists real direct and pivot pairs
            langs_resp = client.get("/languages/translation")
            assert langs_resp.status_code == 200
            langs_data = langs_resp.json()
            assert langs_data["available"] is True
            assert langs_data["direct_pairs_count"] >= 3
            assert langs_data["pivot_pairs_count"] >= 1
            assert (
                langs_data["total_pairs_count"]
                == langs_data["direct_pairs_count"] + langs_data["pivot_pairs_count"]
            )
            pairs = {(p["source_code"], p["target_code"]): p for p in langs_data["pairs"]}
            assert ("es", "en") in pairs and pairs[("es", "en")]["route_type"] == "direct"
            assert ("es", "fr") in pairs and pairs[("es", "fr")]["route_type"] == "pivot"

            # 3. POST /translate (Direct: Spanish -> English with auto-detection)
            es_payload = {
                "text": (
                    "La validación de extremo a extremo a través de la API REST confirma "
                    "que el modelo neuronal traduce con precisión al inglés."
                ),
                "target_language": "en",
            }
            tr_es_en = client.post("/translate", json=es_payload)
            assert tr_es_en.status_code == 200
            tr_es_en_data = tr_es_en.json()
            assert tr_es_en_data["original_text"] == es_payload["text"]
            assert tr_es_en_data["source_language_code"] == "es"
            assert tr_es_en_data["source_language_name"] == "Español"
            assert tr_es_en_data["source_language_name_en"] == "Spanish"
            assert tr_es_en_data["target_language_code"] == "en"
            assert tr_es_en_data["is_direct_translation"] is True
            assert tr_es_en_data["route_type"] == "direct"
            assert tr_es_en_data["steps_count"] == 1
            assert "english" in tr_es_en_data["translated_text"].lower()

            # 4. POST /translate (Pivot: Spanish -> English -> French)
            pivot_payload = {
                "text": (
                    "Buenos días, esta traducción al francés se realiza automáticamente "
                    "a través del inglés como idioma puente."
                ),
                "target_language": "fr",
            }
            tr_es_fr = client.post("/translate", json=pivot_payload)
            assert tr_es_fr.status_code == 200
            tr_es_fr_data = tr_es_fr.json()
            assert tr_es_fr_data["original_text"] == pivot_payload["text"]
            assert tr_es_fr_data["source_language_code"] == "es"
            assert tr_es_fr_data["target_language_code"] == "fr"
            assert tr_es_fr_data["target_language_name"] == "Francés"
            assert tr_es_fr_data["target_language_name_en"] == "French"
            assert tr_es_fr_data["is_direct_translation"] is False
            assert tr_es_fr_data["is_pivot_translation"] is True
            assert tr_es_fr_data["route_type"] == "pivot"
            assert tr_es_fr_data["route_codes"] == ["es", "en", "fr"]
            assert tr_es_fr_data["steps_count"] == 2
            assert tr_es_fr_data["intermediate_languages"] == [
                {"code": "en", "name": "Inglés", "name_en": "English"}
            ]

            # 5. POST /detect verifies the translated French output via HTTP
            det_resp = client.post("/detect", json={"text": tr_es_fr_data["translated_text"]})
            assert det_resp.status_code == 200
            assert det_resp.json()["language_code"] == "fr"
            assert det_resp.json()["language_name"] == "Francés"
            assert det_resp.json()["language_name_en"] == "French"
