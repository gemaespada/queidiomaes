"""API integration, validation, error handling, and security tests for queidiomaes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from queidiomaes.core.config import Settings
from queidiomaes.main import create_app


class TestHealthAndLanguageEndpoints:
    """Verify GET /health, GET /languages/detection, and GET /languages/translation."""

    def test_health_endpoint_differentiates_detection_and_translation_when_no_models_installed(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp = client_no_models.get("/health")
        assert resp.status_code == 200
        body = resp.json()

        assert body["status"] == "degraded"
        assert body["detection_available"] is True
        assert body["translation_available"] is False
        assert body["components"]["detection"]["status"] == "operational"
        assert body["components"]["detection"]["available"] is True
        assert body["components"]["detection"]["supported_languages_count"] >= 50
        assert body["components"]["translation"]["status"] == "no_models_installed"
        assert body["components"]["translation"]["available"] is False
        assert body["components"]["translation"]["engine_loaded"] is True
        assert body["components"]["translation"]["installed_models_count"] == 0

    def test_health_endpoint_reports_healthy_when_translation_models_are_installed(
        self,
        client_with_fake_models: TestClient,
    ) -> None:
        resp = client_with_fake_models.get("/health")
        assert resp.status_code == 200
        body = resp.json()

        assert body["status"] == "healthy"
        assert body["detection_available"] is True
        assert body["translation_available"] is True
        assert body["components"]["translation"]["status"] == "operational"
        assert body["components"]["translation"]["installed_models_count"] == 9

    def test_get_languages_detection_returns_full_dynamic_list(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp = client_no_models.get("/languages/detection")
        assert resp.status_code == 200
        body = resp.json()

        assert body["engine"] == "langdetect"
        assert body["total"] >= 50
        assert len(body["languages"]) == body["total"]
        codes = {item["code"] for item in body["languages"]}
        assert {"es", "en", "fr", "de", "it", "pt", "ja", "ar", "ru", "zh-cn"}.issubset(codes)

    def test_get_languages_translation_when_no_models_installed(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp = client_no_models.get("/languages/translation")
        assert resp.status_code == 200
        body = resp.json()

        assert body["engine"] == "argostranslate"
        assert body["available"] is False
        assert body["installed_models_count"] == 0
        assert body["source_languages"] == []
        assert body["target_languages"] == []
        assert body["pairs"] == []
        assert "queidiomaes-models install" in body["message"]

    def test_get_languages_translation_with_installed_models(
        self,
        client_with_fake_models: TestClient,
    ) -> None:
        resp = client_with_fake_models.get("/languages/translation")
        assert resp.status_code == 200
        body = resp.json()

        assert body["available"] is True
        assert body["installed_models_count"] == 9
        assert body["direct_pairs_count"] == 9
        assert body["pivot_pairs_count"] > 0
        assert body["total_pairs_count"] == body["direct_pairs_count"] + body["pivot_pairs_count"]
        pair_tuples = {(p["source_code"], p["target_code"]) for p in body["pairs"]}
        assert ("es", "en") in pair_tuples
        assert ("en", "es") in pair_tuples
        assert ("en", "fr") in pair_tuples
        assert ("es", "fr") in pair_tuples  # Available via es->en->fr pivot


class TestDetectEndpoint:
    """Verify POST /detect endpoint functionality, warnings, and validations."""

    def test_post_detect_continues_working_even_without_translation_models(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp = client_no_models.post(
            "/detect",
            json={
                "text": (
                    "La detección de idiomas debe seguir funcionando con total normalidad "
                    "aunque no existan modelos de traducción instalados en el sistema."
                )
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["language_code"] == "es"
        assert body["language_name"] == "Español"
        assert body["language_name_en"] == "Spanish"
        assert body["detected_language"] == {
            "code": "es",
            "name": "Español",
            "name_en": "Spanish",
        }
        assert body["confidence"] > 0.90
        assert body["is_reliable"] is True
        assert body["warnings"] == []

    def test_post_detect_short_text_returns_warning(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp = client_no_models.post("/detect", json={"text": "Bonjour"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["is_reliable"] is False
        assert any(w["code"] == "SHORT_TEXT" for w in body["warnings"])
        assert body["warning"] is not None

    @pytest.mark.parametrize(
        ("payload", "expected_code"),
        [
            ({"text": ""}, "EMPTY_TEXT"),
            ({"text": "     "}, "WHITESPACE_ONLY_TEXT"),
            ({"text": "1234567890 !!!"}, "INSUFFICIENT_LINGUISTIC_FEATURES"),
        ],
    )
    def test_post_detect_validation_errors(
        self,
        client_no_models: TestClient,
        payload: dict[str, str],
        expected_code: str,
    ) -> None:
        resp = client_no_models.post("/detect", json=payload)
        assert resp.status_code == 422
        body = resp.json()
        assert body["error"]["code"] == expected_code

    def test_post_detect_rejects_extra_fields_and_wrong_types(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp_extra = client_no_models.post(
            "/detect",
            json={"text": "Valid text here", "unexpected_field": True},
        )
        assert resp_extra.status_code == 422
        assert resp_extra.json()["error"]["code"] == "REQUEST_VALIDATION_ERROR"

        resp_type = client_no_models.post("/detect", json={"text": ["not", "a", "string"]})
        assert resp_type.status_code == 422
        assert resp_type.json()["error"]["code"] == "REQUEST_VALIDATION_ERROR"


class TestTranslateEndpoint:
    """Verify POST /translate endpoint functionality and error responses."""

    def test_post_translate_with_explicit_source_language(
        self,
        client_with_fake_models: TestClient,
    ) -> None:
        text = "Hola, este es un texto de prueba para verificar el sistema de traducción."
        resp = client_with_fake_models.post(
            "/translate",
            json={
                "text": text,
                "source_language": "es",
                "target_language": "en",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["original_text"] == text
        assert (
            body["translated_text"]
            == "Hello, this is a test text to verify the translation system."
        )
        assert body["source_language_code"] == "es"
        assert body["source_language_name"] == "Español"
        assert body["source_language_name_en"] == "Spanish"
        assert body["target_language_code"] == "en"
        assert body["target_language_name"] == "Inglés"
        assert body["target_language_name_en"] == "English"
        assert body["source_detected_automatically"] is False
        assert body["is_direct_translation"] is True
        assert body["route_type"] == "direct"

    def test_post_translate_with_pivot_route_via_intermediate_language(
        self,
        client_with_fake_models: TestClient,
    ) -> None:
        text = "Hola, este es un texto de prueba para verificar el sistema de traducción."
        resp = client_with_fake_models.post(
            "/translate",
            json={
                "text": text,
                "source_language": "es",
                "target_language": "fr",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["original_text"] == text
        assert (
            body["translated_text"]
            == "Bonjour, ceci est un texte de test pour vérifier le système de traduction."
        )
        assert body["source_language_code"] == "es"
        assert body["target_language_code"] == "fr"
        assert body["is_direct_translation"] is False
        assert body["is_pivot_translation"] is True
        assert body["route_type"] == "pivot"
        assert body["route_codes"] == ["es", "en", "fr"]
        assert body["steps_count"] == 2
        assert body["intermediate_languages"] == [
            {"code": "en", "name": "Inglés", "name_en": "English"}
        ]
        assert any(w["code"] == "PIVOT_TRANSLATION_USED" for w in body["warnings"])

    def test_post_translate_with_automatic_source_detection(
        self,
        client_with_fake_models: TestClient,
    ) -> None:
        text = (
            "Good morning, welcome to our multilingual language detection and translation platform."
        )
        resp = client_with_fake_models.post(
            "/translate",
            json={
                "text": text,
                "target_language": "es",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["original_text"] == text
        expected_es = (
            "Buenos días, bienvenido a nuestra plataforma multilingüe "
            "de detección y traducción de idiomas."
        )
        assert body["translated_text"] == expected_es
        assert body["source_language_code"] == "en"
        assert body["source_language_name"] == "Inglés"
        assert body["source_language_name_en"] == "English"
        assert body["target_language_code"] == "es"
        assert body["target_language_name"] == "Español"
        assert body["target_language_name_en"] == "Spanish"
        assert body["source_detected_automatically"] is True
        assert body["detection_confidence"] is not None

    def test_post_translate_returns_503_when_no_models_installed(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp = client_no_models.post(
            "/translate",
            json={
                "text": "Hola, este texto no podrá traducirse sin modelos instalados.",
                "source_language": "es",
                "target_language": "en",
            },
        )
        assert resp.status_code == 503
        body = resp.json()
        assert body["error"]["code"] == "NO_TRANSLATION_MODELS_INSTALLED"

    def test_post_translate_returns_422_for_unavailable_language_pair(
        self,
        client_with_fake_models: TestClient,
    ) -> None:
        resp = client_with_fake_models.post(
            "/translate",
            json={
                "text": "Hola, queremos traducir directamente al alemán pero no hay modelo es->de.",
                "source_language": "es",
                "target_language": "de",
            },
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["error"]["code"] == "TRANSLATION_PAIR_NOT_AVAILABLE"
        assert body["error"]["details"]["source_language"] == "es"
        assert body["error"]["details"]["target_language"] == "de"

    def test_post_translate_returns_422_for_nonexistent_language_code(
        self,
        client_with_fake_models: TestClient,
    ) -> None:
        resp = client_with_fake_models.post(
            "/translate",
            json={
                "text": "Hola mundo",
                "source_language": "es",
                "target_language": "zz",
            },
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["error"]["code"] == "UNSUPPORTED_LANGUAGE_CODE"


class TestSecurityHeadersLimitsAndConfig:
    """Verify security headers, payload limits, CORS, malformed JSON, and privacy guarantees."""

    def test_security_headers_are_attached_to_responses(
        self,
        client_no_models: TestClient,
    ) -> None:
        resp = client_no_models.get("/health", headers={"X-Request-ID": "req-test-123"})
        assert resp.status_code == 200
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["referrer-policy"] == "no-referrer"
        assert resp.headers["cache-control"] == "no-store"
        assert resp.headers["x-request-id"] == "req-test-123"

    def test_payload_size_limit_returns_413_payload_too_large(
        self,
        test_settings: Settings,
    ) -> None:
        small_limit_settings = test_settings.model_copy(
            update={"max_request_body_bytes": 1024, "max_text_length": 5000}
        )
        app = create_app(small_limit_settings)
        with TestClient(app) as client:
            oversized_body = '{"text": "' + ("a" * 1500) + '"}'
            resp = client.post(
                "/detect",
                content=oversized_body,
                headers={"Content-Type": "application/json"},
            )
            assert resp.status_code == 413
            body = resp.json()
            assert body["error"]["code"] == "PAYLOAD_TOO_LARGE"
            assert body["error"]["details"]["max_bytes"] == 1024

    def test_malformed_json_returns_400_without_leaking_user_input(
        self,
        client_no_models: TestClient,
    ) -> None:
        sensitive_fragment = "SECRET_PRIVATE_USER_TEXT_998877"
        malformed = f'{{"text": "{sensitive_fragment}"'  # Missing closing brace
        resp = client_no_models.post(
            "/detect",
            content=malformed,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 400
        body = resp.json()
        assert body["error"]["code"] == "MALFORMED_JSON_REQUEST"
        # Ensure user input fragment is never echoed back in error payload
        assert sensitive_fragment not in resp.text

    def test_cors_allows_configured_origin_and_blocks_unlisted_origin(
        self,
        client_no_models: TestClient,
    ) -> None:
        allowed_resp = client_no_models.options(
            "/detect",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert allowed_resp.status_code == 200
        assert allowed_resp.headers.get("access-control-allow-origin") == "http://localhost:3000"

        blocked_resp = client_no_models.options(
            "/detect",
            headers={
                "Origin": "https://malicious-site.example.com",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert "access-control-allow-origin" not in blocked_resp.headers

    def test_production_settings_forbid_wildcard_cors_and_debug_mode(self) -> None:
        with pytest.raises(ValidationError):
            Settings(
                app_env="production",
                cors_allowed_origins=["*"],
            )

        with pytest.raises(ValidationError):
            Settings(
                app_env="production",
                app_debug=True,
                cors_allowed_origins=["https://queidiomaes.example.com"],
            )

    def test_openapi_schema_and_not_found_handler(
        self,
        client_no_models: TestClient,
    ) -> None:
        openapi_resp = client_no_models.get("/openapi.json")
        assert openapi_resp.status_code == 200
        paths = openapi_resp.json()["paths"]
        assert "/health" in paths
        assert "/languages/detection" in paths
        assert "/languages/translation" in paths
        assert "/detect" in paths
        assert "/translate" in paths

        not_found_resp = client_no_models.get("/nonexistent-endpoint")
        assert not_found_resp.status_code == 404
        assert not_found_resp.json()["error"]["code"] == "RESOURCE_NOT_FOUND"

    def test_settings_parses_comma_separated_and_json_origins_and_validates_min_max(
        self,
    ) -> None:
        s_csv = Settings(cors_allowed_origins="http://localhost:3000, http://localhost:5173")  # type: ignore[arg-type]
        assert s_csv.cors_allowed_origins == ["http://localhost:3000", "http://localhost:5173"]

        s_json = Settings(
            cors_allowed_origins='["http://localhost:4200","http://127.0.0.1:4200"]'  # type: ignore[arg-type]
        )
        assert s_json.cors_allowed_origins == ["http://localhost:4200", "http://127.0.0.1:4200"]

        with pytest.raises(ValidationError):
            Settings(min_text_length=500, max_text_length=100)

    def test_unhandled_internal_exception_is_sanitized_to_500(
        self,
        test_settings: Settings,
    ) -> None:
        from queidiomaes.api.dependencies import get_detection_service

        class BrokenDetector:
            def detect_language(self, _text: str) -> None:
                raise RuntimeError("Sensitive internal database path /var/secrets/db.sqlite")

        app = create_app(test_settings)
        app.dependency_overrides[get_detection_service] = lambda: BrokenDetector()
        with TestClient(app, raise_server_exceptions=False) as client:
            resp = client.post("/detect", json={"text": "Hola mundo"})
            assert resp.status_code == 500
            body = resp.json()
            assert body["error"]["code"] == "INTERNAL_SERVER_ERROR"
            assert "/var/secrets" not in resp.text
