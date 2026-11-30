"""Unit tests for the queidiomaes-models CLI management utility."""

from __future__ import annotations

import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from queidiomaes.cli import models as models_cli


def test_cli_list_installed_when_empty(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(models_cli.argos_package, "get_installed_packages", lambda: [])
    exit_code = models_cli.main(["list-installed"])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "No local translation models are currently installed" in captured.out


def test_cli_list_installed_with_packages(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pkg = SimpleNamespace(
        type="translate",
        from_code="es",
        from_name="Spanish",
        to_code="en",
        to_name="English",
        package_version="1.9",
    )
    monkeypatch.setattr(models_cli.argos_package, "get_installed_packages", lambda: [pkg])
    exit_code = models_cli.main(["list-installed"])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "es (Español / Spanish) -> en (Inglés / English) [v1.9]" in captured.out


def test_cli_list_available_with_filters_and_invalid_codes(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pkg1 = SimpleNamespace(
        type="translate",
        from_code="es",
        from_name="Spanish",
        to_code="en",
        to_name="English",
        package_version="1.9",
    )
    pkg2 = SimpleNamespace(
        type="translate",
        from_code="fr",
        from_name="French",
        to_code="en",
        to_name="English",
        package_version="1.0",
    )
    monkeypatch.setattr(models_cli.argos_package, "update_package_index", lambda: None)
    monkeypatch.setattr(
        models_cli.argos_package,
        "get_available_packages",
        lambda: [pkg1, pkg2],
    )

    exit_code = models_cli.main(["list-available", "--from", "es"])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "es (Español / Spanish) -> en (Inglés / English)" in captured.out
    assert "fr (Francés / French)" not in captured.out

    # Invalid --from or --to code returns exit code 1
    assert models_cli.main(["list-available", "--from", "123"]) == 1
    assert models_cli.main(["list-available", "--to", "invalid_code_format"]) == 1


def test_cli_install_and_uninstall_workflow(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    dummy_archive = tmp_path / "es_en.argosmodel"
    with zipfile.ZipFile(dummy_archive, "w") as zf:
        zf.writestr("es_en/metadata.json", '{"from_code": "es", "to_code": "en"}')

    avail_pkg = MagicMock()
    avail_pkg.type = "translate"
    avail_pkg.from_code = "es"
    avail_pkg.to_code = "en"
    avail_pkg.download.return_value = dummy_archive

    installed_paths: list[Path] = []
    uninstalled_pkgs: list[object] = []

    monkeypatch.setattr(models_cli.argos_package, "get_installed_packages", lambda: [])
    monkeypatch.setattr(models_cli.argos_package, "update_package_index", lambda: None)
    monkeypatch.setattr(models_cli.argos_package, "get_available_packages", lambda: [avail_pkg])
    monkeypatch.setattr(
        models_cli.argos_package,
        "install_from_path",
        lambda p: installed_paths.append(p),
    )

    exit_code = models_cli.main(["install", "--from", "es", "--to", "en"])
    assert exit_code == 0
    assert installed_paths == [dummy_archive]

    # Now simulate package is installed and test uninstall
    monkeypatch.setattr(models_cli.argos_package, "get_installed_packages", lambda: [avail_pkg])
    monkeypatch.setattr(
        models_cli.argos_package,
        "uninstall",
        lambda p: uninstalled_pkgs.append(p),
    )
    uninstall_code = models_cli.main(["uninstall", "--from", "es", "--to", "en"])
    assert uninstall_code == 0
    assert uninstalled_pkgs == [avail_pkg]


def test_cli_install_validation_already_installed_and_missing_package(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Invalid codes or identical source/target codes
    assert models_cli.main(["install", "--from", "123", "--to", "en"]) == 1
    assert models_cli.main(["install", "--from", "es", "--to", "es"]) == 1

    existing_pkg = SimpleNamespace(type="translate", from_code="es", to_code="en")
    monkeypatch.setattr(
        models_cli.argos_package,
        "get_installed_packages",
        lambda: [existing_pkg],
    )
    assert models_cli.main(["install", "--from", "es", "--to", "en"]) == 0

    monkeypatch.setattr(models_cli.argos_package, "get_installed_packages", lambda: [])
    monkeypatch.setattr(models_cli.argos_package, "update_package_index", lambda: None)
    monkeypatch.setattr(models_cli.argos_package, "get_available_packages", lambda: [])
    assert models_cli.main(["install", "--from", "es", "--to", "de"]) == 1


def test_cli_install_file_security_validations_and_uninstall_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    installed: list[Path] = []
    monkeypatch.setattr(
        models_cli.argos_package,
        "install_from_path",
        lambda p: installed.append(p),
    )

    # 1. Missing file
    missing_file = tmp_path / "does_not_exist.argosmodel"
    assert models_cli.main(["install-file", str(missing_file)]) == 1

    # 2. Disallowed file extension
    bad_ext = tmp_path / "malicious.py"
    bad_ext.write_text("print('evil')", encoding="utf-8")
    assert models_cli.main(["install-file", str(bad_ext)]) == 1

    # 3. Corrupted / non-ZIP file with .argosmodel extension
    corrupt_archive = tmp_path / "corrupt.argosmodel"
    corrupt_archive.write_bytes(b"not a valid zip file")
    assert models_cli.main(["install-file", str(corrupt_archive)]) == 1

    # 4. Unsafe ZIP archive containing path traversal ('..')
    traversal_archive = tmp_path / "traversal.argosmodel"
    with zipfile.ZipFile(traversal_archive, "w") as zf:
        zf.writestr("../escaped.txt", "malicious content")
    assert models_cli.main(["install-file", str(traversal_archive)]) == 1
    assert len(installed) == 0

    # 5. Valid .argosmodel ZIP archive
    valid_archive = tmp_path / "valid.argosmodel"
    with zipfile.ZipFile(valid_archive, "w") as zf:
        zf.writestr("translate-es_en/metadata.json", '{"from_code": "es", "to_code": "en"}')
    assert models_cli.main(["install-file", str(valid_archive)]) == 0
    assert len(installed) == 1

    # 6. Uninstall non-installed or invalid code
    monkeypatch.setattr(models_cli.argos_package, "get_installed_packages", lambda: [])
    assert models_cli.main(["uninstall", "--from", "es", "--to", "en"]) == 1
    assert models_cli.main(["uninstall", "--from", "bad_code", "--to", "en"]) == 1


def test_cli_catalog_report_and_install_recommended_dry_run(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    pkg_es_en = SimpleNamespace(
        type="translate",
        code="translate-es_en",
        from_code="es",
        from_name="Spanish",
        to_code="en",
        to_name="English",
        package_version="1.9",
        argos_version="1.9",
        links=["https://argos-net.com/v1/translate-es_en-1_9.argosmodel"],
        dependencies=[],
    )
    pkg_en_fr = SimpleNamespace(
        type="translate",
        code="translate-en_fr",
        from_code="en",
        from_name="English",
        to_code="fr",
        to_name="French",
        package_version="1.9",
        argos_version="1.9",
        links=["https://argos-net.com/v1/translate-en_fr-1_9.argosmodel"],
        dependencies=[],
    )

    import queidiomaes.services.catalog as catalog_mod

    monkeypatch.setattr(catalog_mod.argos_package, "update_package_index", lambda: None)
    monkeypatch.setattr(catalog_mod.argos_package, "get_installed_packages", lambda: [pkg_es_en])
    monkeypatch.setattr(
        catalog_mod.argos_package,
        "get_available_packages",
        lambda: [pkg_es_en, pkg_en_fr],
    )

    report_code = models_cli.main(["catalog-report", "--budget-gb", "5.0"])
    assert report_code == 0
    report_out = capsys.readouterr().out
    assert "Argos Translate Official Catalog Audit Report" in report_out

    dry_code = models_cli.main(
        ["install-recommended", "--languages", "es,fr", "--budget-gb", "5.0", "--dry-run"]
    )
    assert dry_code == 0
    dry_out = capsys.readouterr().out
    assert "Dry-run complete" in dry_out

    # Invalid language code in --languages returns 1
    bad_code = models_cli.main(["install-recommended", "--languages", "es,123", "--dry-run"])
    assert bad_code == 1
