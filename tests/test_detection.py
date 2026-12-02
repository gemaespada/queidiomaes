"""Comprehensive tests for language detection service, profiles, and language name resolution."""

from __future__ import annotations

import pytest

from queidiomaes.core.config import Settings
from queidiomaes.core.exceptions import (
    InsufficientTextForDetectionError,
    InvalidTextInputError,
)
from queidiomaes.services.detection import LanguageDetectionService
from queidiomaes.utils.language_names import get_language_name, get_language_name_en


class TestDynamicLanguageProfilesAndNames:
    """Verify dynamic discovery of all langdetect profiles and ISO name resolution."""

    def test_discovers_all_installed_langdetect_profiles_without_artificial_limit(
        self,
        detection_service: LanguageDetectionService,
    ) -> None:
        response = detection_service.get_supported_languages()
        assert response.engine == "langdetect"
        # langdetect ships with 55 language profiles; ensure no reduced 4-5 language filter exists
        assert response.total >= 50
        assert len(response.languages) == response.total

        codes = {lang.code for lang in response.languages}
        expected_subset = {
            "af",
            "ar",
            "bg",
            "bn",
            "ca",
            "cs",
            "cy",
            "da",
            "de",
            "el",
            "en",
            "es",
            "et",
            "fa",
            "fi",
            "fr",
            "gu",
            "he",
            "hi",
            "hr",
            "hu",
            "id",
            "it",
            "ja",
            "kn",
            "ko",
            "lt",
            "lv",
            "mk",
            "ml",
            "mr",
            "ne",
            "nl",
            "no",
            "pa",
            "pl",
            "pt",
            "ro",
            "ru",
            "sk",
            "sl",
            "so",
            "sq",
            "sv",
            "sw",
            "ta",
            "te",
            "th",
            "tl",
            "tr",
            "uk",
            "ur",
            "vi",
            "zh-cn",
            "zh-tw",
        }
        assert expected_subset.issubset(codes)

    def test_all_discovered_profiles_resolve_to_human_readable_names(
        self,
        detection_service: LanguageDetectionService,
    ) -> None:
        response = detection_service.get_supported_languages()
        by_code = {item.code: (item.name, item.name_en) for item in response.languages}

        assert by_code["es"] == ("Español", "Spanish")
        assert by_code["en"] == ("Inglés", "English")
        assert by_code["fr"] == ("Francés", "French")
        assert by_code["de"] == ("Alemán", "German")
        assert by_code["it"] == ("Italiano", "Italian")
        assert by_code["pt"] == ("Portugués", "Portuguese")
        assert by_code["el"] == ("Griego", "Greek")
        assert by_code["zh-cn"] == ("Chino (Simplificado)", "Chinese (Simplified)")
        assert by_code["zh-tw"] == ("Chino (Tradicional)", "Chinese (Traditional)")

        for lang in response.languages:
            assert isinstance(lang.name, str) and len(lang.name.strip()) > 0
            assert isinstance(lang.name_en, str) and len(lang.name_en.strip()) > 0

    def test_unknown_language_code_falls_back_gracefully_without_error(self) -> None:
        assert get_language_name("xx-unknown") == "xx-unknown"
        assert get_language_name_en("xx-unknown") == "xx-unknown"
        assert get_language_name("zz") == "zz"
        assert get_language_name("custom", fallback_name="Custom Language") == "Custom Language"
        assert get_language_name("pt-br") == "Portugués (Brasil)"
        assert get_language_name_en("pt-br") == "Portuguese (Brazil)"


class TestMultilingualDetection:
    """Verify language detection across multiple languages, scripts, and text characteristics."""

    @pytest.mark.parametrize(
        ("expected_code", "expected_name", "sample_text"),
        [
            (
                "es",
                "Spanish",
                "El desarrollo de software moderno requiere una arquitectura modular, "
                "pruebas automatizadas rigurosas y una gestión cuidadosa de la seguridad.",
            ),
            (
                "en",
                "English",
                "Modern software engineering relies on clean modular architecture, "
                "automated testing suites, and comprehensive security validation.",
            ),
            (
                "fr",
                "French",
                "Le développement logiciel moderne repose sur une architecture modulaire, "
                "des tests automatisés rigoureux et une sécurité applicative solide.",
            ),
            (
                "de",
                "German",
                "Die moderne Softwareentwicklung erfordert eine modulare Architektur, "
                "umfassende automatisierte Tests und höchste Sicherheitsstandards.",
            ),
            (
                "it",
                "Italian",
                "Lo sviluppo del software moderno richiede un'architettura modulare, "
                "test automatizzati completi e un'elevata attenzione alla sicurezza.",
            ),
            (
                "pt",
                "Portuguese",
                "O desenvolvimento de software moderno exige uma arquitetura modular, "
                "testes automatizados rigorosos e práticas sólidas de segurança.",
            ),
            (
                "ca",
                "Catalan",
                "El desenvolupament de programari modern requereix una arquitectura modular "
                "i proves automatitzades per garantir la qualitat del sistema.",
            ),
            (
                "nl",
                "Dutch",
                "Moderne softwareontwikkeling vereist een modulaire architectuur, "
                "uitgebreide geautomatiseerde tests en strikte beveiligingsmaatregelen.",
            ),
            (
                "ru",
                "Russian",
                "Современная разработка программного обеспечения требует модульной архитектуры, "
                "автоматизированного тестирования и высокого уровня безопасности.",
            ),
            (
                "ar",
                "Arabic",
                "يتطلب تطوير البرمجيات الحديثة بنية معمارية معيارية واختبارات آلية شاملة "
                "لضمان الجودة والأمان والموثوقية العالية في جميع الأنظمة.",
            ),
            (
                "ja",
                "Japanese",
                "現代のソフトウェア開発では、モジュラーアーキテクチャ、自動化されたテスト、"
                "そして高度なセキュリティ対策が不可欠です。",
            ),
            (
                "zh-cn",
                "Chinese (Simplified)",
                "现代软件开发需要模块化的系统架构、全面的自动化测试以及严格的安全与隐私保护机制。",
            ),
            (
                "el",
                "Greek",
                "Η σύγχρονη ανάπτυξη λογισμικού απαιτεί αρθρωτή αρχιτεκτονική, "
                "αυτοματοποιημένες δοκιμές και υψηλά πρότυπα ασφάλειας.",
            ),
            (
                "hi",
                "Hindi",
                "आधुनिक सॉफ़्टवेयर विकास के लिए मॉड्यूलर आर्किटेक्चर, स्वचालित परीक्षण "
                "और उच्च सुरक्षा मानकों की आवश्यकता होती है।",
            ),
            (
                "ko",
                "Korean",
                "현대 소프트웨어 개발에는 모듈식 아키텍처, 철저한 자동화 테스트 및 "
                "강력한 보안 표준이 필수적으로 요구됩니다.",
            ),
            (
                "tr",
                "Turkish",
                "Modern yazılım geliştirme süreçleri, modüler bir mimari, kapsamlı "
                "otomatik testler ve güçlü güvenlik önlemleri gerektirmektedir.",
            ),
            (
                "pl",
                "Polish",
                "Nowoczesne tworzenie oprogramowania wymaga modułowej architektury, "
                "automatycznych testów oraz rygorystycznych standardów bezpieczeństwa.",
            ),
            (
                "sv",
                "Swedish",
                "Modern mjukvaruutveckling kräver en modulär arkitektur, omfattande "
                "automatiserade tester och höga säkerhetsstandarder.",
            ),
        ],
    )
    def test_detects_diverse_languages_and_alphabets(
        self,
        detection_service: LanguageDetectionService,
        expected_code: str,
        expected_name: str,
        sample_text: str,
    ) -> None:
        result = detection_service.detect_language(sample_text)
        assert result.language_code == expected_code
        assert result.language_name_en == expected_name
        assert result.language_name == get_language_name(expected_code)
        assert result.detected_language is not None
        assert result.detected_language.code == expected_code
        assert result.detected_language.name_en == expected_name
        assert result.detected_language.name == get_language_name(expected_code)
        assert result.detection_status == "confirmed"
        assert result.confidence is not None
        assert result.confidence >= 0.80
        assert result.is_reliable is True
        assert result.warnings == []
        assert result.warning is None
        assert len(result.candidates) >= 1

    def test_deterministic_reproducibility_across_repeated_calls(
        self,
        detection_service: LanguageDetectionService,
    ) -> None:
        text = "Bonjour, ceci est une phrase courte pour vérifier la reproductibilité."
        results = [detection_service.detect_language(text) for _ in range(10)]
        first = results[0]
        for res in results[1:]:
            assert res.language_code == first.language_code
            assert res.confidence == first.confidence
            assert res.candidates == first.candidates

    def test_long_text_detection_with_accents_and_special_characters(
        self,
        detection_service: LanguageDetectionService,
    ) -> None:
        paragraph = (
            "¡Atención! La lingüística computacional y el procesamiento del lenguaje natural "
            "(PLN) permiten analizar textos con signos diacríticos como á, é, í, ó, ú, ü y ñ, "
            "además de símbolos especiales (§, ©, «comillas», —guiones largos— y emojis 🌍🚀). "
        ) * 15
        result = detection_service.detect_language(paragraph)
        assert result.language_code == "es"
        assert result.language_name == "Español"
        assert result.language_name_en == "Spanish"
        assert result.confidence is not None and result.confidence > 0.95
        assert result.is_reliable is True

    def test_short_text_attaches_short_text_warning(
        self,
        detection_service: LanguageDetectionService,
    ) -> None:
        result = detection_service.detect_language("Hola mundo")
        warning_codes = {w.code for w in result.warnings}
        assert "SHORT_TEXT" in warning_codes
        assert result.detection_status == "uncertain"
        assert result.is_reliable is False
        assert result.confidence is not None
        assert result.confidence < 0.90
        assert result.warning is not None
        assert "short" in result.warning.lower()

    @pytest.mark.parametrize(
        "single_word",
        ["Hello", "Hello!", "Hello ", "Hola", "Bonjour", "Ciao", "Danke"],
    )
    def test_single_short_words_are_marked_undetermined_without_false_100_percent(
        self,
        detection_service: LanguageDetectionService,
        single_word: str,
    ) -> None:
        result = detection_service.detect_language(single_word)
        assert result.detection_status == "undetermined"
        assert result.is_reliable is False
        assert result.language_code is None
        assert result.language_name is None
        assert result.detected_language is None
        assert result.confidence is None
        assert result.candidates == []
        assert result.status_message is not None
        assert "no se puede determinar con seguridad" in result.status_message.lower()
        warning_codes = {w.code for w in result.warnings}
        assert "INSUFFICIENT_TEXT_LENGTH" in warning_codes

    @pytest.mark.parametrize(
        ("phrase", "expected_code"),
        [
            ("Thank you", "en"),
            ("Good morning", "en"),
            ("Buenos días", "es"),
            ("Je vous remercie", "fr"),
            ("Ich verstehe nicht", "de"),
        ],
    )
    def test_short_multi_word_phrases_return_uncertain_calibrated_detection(
        self,
        detection_service: LanguageDetectionService,
        phrase: str,
        expected_code: str,
    ) -> None:
        result = detection_service.detect_language(phrase)
        assert result.detection_status == "uncertain"
        assert result.is_reliable is False
        assert result.language_code == expected_code
        assert result.confidence is not None
        # Calibrated confidence must never claim 100% on short uncertain texts
        assert result.confidence <= 0.85
        assert result.status_message is not None
        assert len(result.warnings) >= 1

    def test_multilingual_or_ambiguous_text_handling(
        self,
        detection_service: LanguageDetectionService,
    ) -> None:
        mixed_text = "Hello world, bonjour tout le monde, hola amigos, guten Tag zusammen."
        result = detection_service.detect_language(mixed_text)
        assert result.language_code in detection_service.get_supported_codes()
        assert result.confidence is not None
        assert len(result.candidates) >= 1


class TestDetectionValidationAndErrors:
    """Verify rigorous input validation and error handling for language detection."""

    @pytest.mark.parametrize(
        ("invalid_input", "expected_error_code"),
        [
            ("", "EMPTY_TEXT"),
            ("   \t\n  ", "WHITESPACE_ONLY_TEXT"),
            (None, "INVALID_TEXT_TYPE"),
            (12345, "INVALID_TEXT_TYPE"),
            ("Texto con byte nulo \x00 infiltrado", "INVALID_TEXT_CHARACTERS"),
        ],
    )
    def test_rejects_empty_whitespace_and_invalid_type_inputs(
        self,
        detection_service: LanguageDetectionService,
        invalid_input: object,
        expected_error_code: str,
    ) -> None:
        with pytest.raises(InvalidTextInputError) as exc_info:
            detection_service.detect_language(invalid_input)
        assert exc_info.value.error_code == expected_error_code
        assert exc_info.value.status_code == 422

    def test_rejects_text_exceeding_configured_maximum_length(
        self,
        test_settings: Settings,
    ) -> None:
        custom_settings = test_settings.model_copy(update={"max_text_length": 100})
        service = LanguageDetectionService(settings=custom_settings)
        too_long = "a" * 101

        with pytest.raises(InvalidTextInputError) as exc_info:
            service.detect_language(too_long)
        assert exc_info.value.error_code == "TEXT_TOO_LONG"
        assert exc_info.value.details["max_length"] == 100

    @pytest.mark.parametrize(
        "non_linguistic_text",
        [
            "1234567890",
            "?!@#$%^&*()_+-=[]{};':,./<>?",
            "🚀🌍🔥✨🎉 2026 !!!",
        ],
    )
    def test_rejects_inputs_without_linguistic_characters(
        self,
        detection_service: LanguageDetectionService,
        non_linguistic_text: str,
    ) -> None:
        with pytest.raises(InsufficientTextForDetectionError) as exc_info:
            detection_service.detect_language(non_linguistic_text)
        assert exc_info.value.error_code == "INSUFFICIENT_LINGUISTIC_FEATURES"
        assert exc_info.value.status_code == 422
