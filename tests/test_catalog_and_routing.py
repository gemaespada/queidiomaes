"""Unit tests for ModelCatalogService, storage budget enforcement, and pivot route planning."""

from __future__ import annotations

import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from queidiomaes.core.config import Settings
from queidiomaes.core.exceptions import (
    TranslationEngineError,
    TranslationPairNotAvailableError,
)
from queidiomaes.services.catalog import ModelCatalogService
from queidiomaes.services.detection import LanguageDetectionService
from queidiomaes.services.translation.service import TranslationService
from tests.conftest import FakeTranslationEngine


class TestTranslationRoutingAndPivotTransparency:
    """Verify direct vs. pivot route selection, cycle avoidance, and intermediate step errors."""

    def test_direct_route_is_prioritized_over_pivot_route_when_both_exist(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        # Both es->pt (direct, 1 hop) and es->en->pt (pivot, 2 hops) are available
        engine = FakeTranslationEngine(
            installed_pairs=[
                ("es", "en"),
                ("en", "pt"),
                ("es", "pt"),
            ],
            dictionary={
                ("es", "pt", "Hola amigo"): "Olá amigo (directo)",
            },
        )
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        result = service.translate(text="Hola amigo", source_language="es", target_language="pt")
        assert result.is_direct_translation is True
        assert result.is_pivot_translation is False
        assert result.route_type == "direct"
        assert result.steps_count == 1
        assert result.route_codes == ["es", "pt"]
        assert result.intermediate_languages == []
        assert result.translated_text == "Olá amigo (directo)"

    def test_indirect_pivot_route_via_intermediate_language_with_full_metadata(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        # es->en and en->fr are installed, but es->fr is NOT installed directly
        engine = FakeTranslationEngine(
            installed_pairs=[
                ("es", "en"),
                ("en", "fr"),
            ],
            dictionary={
                ("es", "en", "Buenos días"): "Good morning",
                ("en", "fr", "Good morning"): "Bonjour",
            },
        )
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        result = service.translate(text="Buenos días", source_language="es", target_language="fr")
        assert result.is_direct_translation is False
        assert result.is_pivot_translation is True
        assert result.route_type == "pivot"
        assert result.steps_count == 2
        assert result.route_codes == ["es", "en", "fr"]
        assert len(result.intermediate_languages) == 1
        assert result.intermediate_languages[0].code == "en"
        assert result.intermediate_languages[0].name == "Inglés"
        assert result.intermediate_languages[0].name_en == "English"
        assert result.translated_text == "Bonjour"
        assert any(w.code == "PIVOT_TRANSLATION_USED" for w in result.warnings)

    def test_cycle_avoidance_and_incomplete_route_rejection(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        # Graph has a cycle es <-> en and an isolated de -> it edge; es -> it is unreachable
        engine = FakeTranslationEngine(
            installed_pairs=[
                ("es", "en"),
                ("en", "es"),
                ("de", "it"),
            ],
        )
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        with pytest.raises(TranslationPairNotAvailableError) as exc_info:
            service.translate(text="Hola mundo", source_language="es", target_language="it")
        assert exc_info.value.status_code == 422
        assert exc_info.value.details["available_targets_for_source"] == ["en"]

    def test_error_during_intermediate_pivot_step_is_controlled(
        self,
        test_settings: Settings,
        detection_service: LanguageDetectionService,
    ) -> None:
        # First step es->en succeeds, second step en->fr fails
        engine = FakeTranslationEngine(
            installed_pairs=[("es", "en"), ("en", "fr")],
            fail_on_step=("en", "fr"),
        )
        service = TranslationService(
            settings=test_settings,
            detection_service=detection_service,
            engine=engine,
        )

        with pytest.raises(TranslationEngineError) as exc_info:
            service.translate(text="Hola mundo", source_language="es", target_language="fr")
        assert exc_info.value.status_code == 500
        assert "en->fr" in exc_info.value.message


class TestModelCatalogAndStorageBudget:
    """Verify catalog discovery, deduplication, storage budget calculation, and error handling."""

    def test_catalog_discovery_deduplication_and_bilingual_names(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        inst_dir = tmp_path / "es_en_pkg"
        inst_dir.mkdir()
        (inst_dir / "model.bin").write_bytes(b"x" * 1024)

        installed_pkg = SimpleNamespace(
            type="translate",
            code="translate-es_en",
            from_code="es",
            from_name="Spanish",
            to_code="en",
            to_name="English",
            package_version="1.9",
            argos_version="1.9.0",
            package_path=inst_dir,
            links=["https://argos-net.com/v1/translate-es_en-1_9.argosmodel"],
            dependencies=[],
        )
        avail_dup = SimpleNamespace(
            type="translate",
            code="translate-es_en",
            from_code="es",
            from_name="Spanish",
            to_code="en",
            to_name="English",
            package_version="1.9",
            argos_version="1.9.0",
            links=["https://argos-net.com/v1/translate-es_en-1_9.argosmodel"],
            dependencies=[],
        )
        avail_fr = SimpleNamespace(
            type="translate",
            code="translate-en_fr",
            from_code="en",
            from_name="English",
            to_code="fr",
            to_name="French",
            package_version="1.9",
            argos_version="1.9.0",
            links=["https://argos-net.com/v1/translate-en_fr-1_9.argosmodel"],
            dependencies=[],
        )

        import queidiomaes.services.catalog as catalog_mod

        monkeypatch.setattr(catalog_mod.argos_package, "update_package_index", lambda: None)
        monkeypatch.setattr(
            catalog_mod.argos_package,
            "get_installed_packages",
            lambda: [installed_pkg],
        )
        monkeypatch.setattr(
            catalog_mod.argos_package,
            "get_available_packages",
            lambda: [installed_pkg, avail_dup, avail_fr],
        )

        service = ModelCatalogService(default_budget_gb=1.0)
        report = service.audit_catalog(refresh_index=True, probe_remote_sizes=False)

        assert report.total_available_packages == 2  # Duplicate es->en deduplicated
        assert report.installed_packages_count == 1
        assert report.remaining_installable_count == 1
        assert report.installed_disk_bytes == 1024

        by_pair = {(p.from_code, p.to_code): p for p in report.packages}
        assert by_pair[("es", "en")].from_name == "Español"
        assert by_pair[("es", "en")].from_name_en == "Spanish"
        assert by_pair[("es", "en")].is_installed is True
        assert by_pair[("en", "fr")].to_name == "Francés"
        assert by_pair[("en", "fr")].to_name_en == "French"
        assert by_pair[("en", "fr")].is_installed is False

    def test_storage_budget_selection_and_install_failures(
        self,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: Path,
    ) -> None:
        valid_zip = tmp_path / "en_fr.argosmodel"
        with zipfile.ZipFile(valid_zip, "w") as zf:
            zf.writestr("en_fr/metadata.json", "{}")

        corrupt_zip = tmp_path / "fr_en.argosmodel"
        corrupt_zip.write_bytes(b"corrupted download bytes")

        pkg_es_en = SimpleNamespace(
            type="translate",
            code="translate-es_en",
            from_code="es",
            from_name="Spanish",
            to_code="en",
            to_name="English",
            package_version="1.9",
            argos_version="1.9",
            package_path=tmp_path,
            links=["https://example.com/es_en.argosmodel"],
            dependencies=[],
        )
        pkg_en_fr = MagicMock()
        pkg_en_fr.type = "translate"
        pkg_en_fr.code = "translate-en_fr"
        pkg_en_fr.from_code = "en"
        pkg_en_fr.from_name = "English"
        pkg_en_fr.to_code = "fr"
        pkg_en_fr.to_name = "French"
        pkg_en_fr.package_version = "1.9"
        pkg_en_fr.argos_version = "1.9"
        pkg_en_fr.links = ["https://example.com/en_fr.argosmodel"]
        pkg_en_fr.dependencies = []
        pkg_en_fr.download.return_value = valid_zip

        pkg_fr_en = MagicMock()
        pkg_fr_en.type = "translate"
        pkg_fr_en.code = "translate-fr_en"
        pkg_fr_en.from_code = "fr"
        pkg_fr_en.from_name = "French"
        pkg_fr_en.to_code = "en"
        pkg_fr_en.to_name = "English"
        pkg_fr_en.package_version = "1.9"
        pkg_fr_en.argos_version = "1.9"
        pkg_fr_en.links = ["https://example.com/fr_en.argosmodel"]
        pkg_fr_en.dependencies = []
        pkg_fr_en.download.return_value = corrupt_zip

        pkg_de_en = MagicMock()
        pkg_de_en.type = "translate"
        pkg_de_en.code = "translate-de_en"
        pkg_de_en.from_code = "de"
        pkg_de_en.from_name = "German"
        pkg_de_en.to_code = "en"
        pkg_de_en.to_name = "English"
        pkg_de_en.package_version = "1.3"
        pkg_de_en.argos_version = "1.3"
        pkg_de_en.links = ["https://example.com/de_en.argosmodel"]
        pkg_de_en.dependencies = []

        import queidiomaes.services.catalog as catalog_mod

        monkeypatch.setattr(catalog_mod.argos_package, "update_package_index", lambda: None)
        monkeypatch.setattr(
            catalog_mod.argos_package,
            "get_installed_packages",
            lambda: [pkg_es_en],
        )
        monkeypatch.setattr(
            catalog_mod.argos_package,
            "get_available_packages",
            lambda: [pkg_es_en, pkg_en_fr, pkg_fr_en, pkg_de_en],
        )
        monkeypatch.setattr(catalog_mod.argos_package, "install_from_path", lambda _p: None)

        # Set a tight budget (~0.12 GB = ~123 MB) so only 1 new package (~93 MB est) fits
        service = ModelCatalogService(default_budget_gb=0.12)
        report = service.audit_catalog(probe_remote_sizes=False, budget_gb=0.12)
        selected = service.select_packages_for_budget(report, target_languages=["fr", "de"])
        assert len(selected) == 1

        results = service.install_selected_packages(
            [
                ("es", "en"),  # already_installed
                ("en", "fr"),  # fits budget -> installed
                ("de", "en"),  # exceeds 0.12 GB budget -> skipped_budget
                ("xx", "yy"),  # missing in catalog -> failed
            ],
            budget_gb=0.12,
            probe_remote_sizes=False,
        )
        statuses = {(r.from_code, r.to_code): r.status for r in results}
        assert statuses[("es", "en")] == "already_installed"
        assert statuses[("en", "fr")] == "installed"
        assert statuses[("de", "en")] == "skipped_budget"
        assert statuses[("xx", "yy")] == "failed"

        # Verify corrupted ZIP download is caught as 'failed'
        corrupt_results = service.install_selected_packages(
            [("fr", "en")],
            budget_gb=1.0,
            probe_remote_sizes=False,
        )
        assert corrupt_results[0].status == "failed"
        assert "validation failed" in corrupt_results[0].message.lower()
