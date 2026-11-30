"""CLI tool for inspecting, auditing, installing, and uninstalling local Argos Translate models.

Usage examples:
    python -m queidiomaes.cli.models list-installed
    python -m queidiomaes.cli.models list-available --from es
    python -m queidiomaes.cli.models catalog-report --probe-sizes
    python -m queidiomaes.cli.models install --from es --to en
    python -m queidiomaes.cli.models install-recommended --languages es,fr,de,it,pt --budget-gb 5.0
    python -m queidiomaes.cli.models install-file /path/to/translate-es_en.argosmodel
    python -m queidiomaes.cli.models uninstall --from es --to en
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

import argostranslate.package as argos_package

from queidiomaes.core.config import get_settings
from queidiomaes.core.exceptions import UnsupportedLanguageCodeError
from queidiomaes.services.catalog import ModelCatalogService, verify_safe_argos_zip
from queidiomaes.utils.language_names import get_language_name, get_language_name_en
from queidiomaes.utils.validators import normalize_and_validate_language_code

__all__ = ["argos_package", "build_parser", "main"]


def _validate_cli_lang_code(code: str, flag_name: str) -> str | None:
    """Validate and normalize a CLI language code argument, printing an error if invalid."""
    try:
        return normalize_and_validate_language_code(code, field_name=flag_name)
    except UnsupportedLanguageCodeError as exc:
        print(f"Error: {exc.message}", file=sys.stderr)
        return None


def _cmd_list_installed() -> int:
    """List all locally installed Argos Translate translation packages (offline)."""
    packages = [
        pkg
        for pkg in argos_package.get_installed_packages()
        if getattr(pkg, "type", "translate") == "translate"
        and getattr(pkg, "from_code", None)
        and getattr(pkg, "to_code", None)
    ]
    if not packages:
        print("No local translation models are currently installed.")
        print("Tip: Install a model with: queidiomaes-models install --from es --to en")
        return 0

    packages.sort(key=lambda p: (str(p.from_code), str(p.to_code)))
    print(f"Installed translation models ({len(packages)}):")
    for pkg in packages:
        src_code = str(pkg.from_code).strip().lower()
        tgt_code = str(pkg.to_code).strip().lower()
        src_name = get_language_name(src_code, fallback_name=getattr(pkg, "from_name", None))
        src_en = get_language_name_en(src_code, fallback_name=getattr(pkg, "from_name", None))
        tgt_name = get_language_name(tgt_code, fallback_name=getattr(pkg, "to_name", None))
        tgt_en = get_language_name_en(tgt_code, fallback_name=getattr(pkg, "to_name", None))
        version = getattr(pkg, "package_version", "unknown") or "unknown"
        print(
            f"  - {src_code} ({src_name} / {src_en}) -> "
            f"{tgt_code} ({tgt_name} / {tgt_en}) [v{version}]"
        )
    return 0


def _cmd_list_available(from_code: str | None, to_code: str | None) -> int:
    """Fetch remote Argos package index and list downloadable language pairs."""
    norm_from: str | None = None
    norm_to: str | None = None
    if from_code is not None:
        norm_from = _validate_cli_lang_code(from_code, "--from")
        if norm_from is None:
            return 1
    if to_code is not None:
        norm_to = _validate_cli_lang_code(to_code, "--to")
        if norm_to is None:
            return 1

    print("Updating Argos Translate package index...")
    argos_package.update_package_index()
    available = [
        pkg
        for pkg in argos_package.get_available_packages()
        if getattr(pkg, "type", "translate") == "translate"
        and getattr(pkg, "from_code", None)
        and getattr(pkg, "to_code", None)
    ]

    if norm_from:
        available = [p for p in available if str(p.from_code).strip().lower() == norm_from]
    if norm_to:
        available = [p for p in available if str(p.to_code).strip().lower() == norm_to]

    if not available:
        print("No matching translation packages found in the remote index.")
        return 0

    available.sort(key=lambda p: (str(p.from_code), str(p.to_code)))
    print(f"Available translation packages ({len(available)}):")
    for pkg in available:
        src_code = str(pkg.from_code).strip().lower()
        tgt_code = str(pkg.to_code).strip().lower()
        src_name = get_language_name(src_code, fallback_name=getattr(pkg, "from_name", None))
        src_en = get_language_name_en(src_code, fallback_name=getattr(pkg, "from_name", None))
        tgt_name = get_language_name(tgt_code, fallback_name=getattr(pkg, "to_name", None))
        tgt_en = get_language_name_en(tgt_code, fallback_name=getattr(pkg, "to_name", None))
        version = getattr(pkg, "package_version", "unknown") or "unknown"
        print(
            f"  - {src_code} ({src_name} / {src_en}) -> "
            f"{tgt_code} ({tgt_name} / {tgt_en}) [v{version}]"
        )
    return 0


def _cmd_catalog_report(probe_sizes: bool, budget_gb: float | None) -> int:
    """Audit the official Argos catalog and print an inventory & storage summary."""
    settings = get_settings()
    effective_budget = budget_gb if budget_gb is not None else settings.model_storage_budget_gb
    catalog = ModelCatalogService(default_budget_gb=effective_budget)
    report = catalog.audit_catalog(
        refresh_index=True,
        probe_remote_sizes=probe_sizes,
        budget_gb=effective_budget,
    )

    print("=== Argos Translate Official Catalog Audit Report ===")
    print(f"Total available packages:          {report.total_available_packages}")
    print(f"Unique source languages:           {report.source_languages_count}")
    print(f"Unique target languages:           {report.target_languages_count}")
    print(f"Direct translation pairs:          {report.direct_pairs_count}")
    print(f"Currently installed packages:      {report.installed_packages_count}")
    print(f"Remaining installable packages:    {report.remaining_installable_count}")
    print(f"Installed models disk usage:       {report.installed_disk_bytes / (1024**2):.2f} MB")
    print(
        f"Total catalog download size:       "
        f"{report.total_catalog_download_bytes / (1024**3):.2f} GB "
        f"({report.total_catalog_download_bytes / (1024**2):.2f} MB)"
    )
    print(
        f"Estimated full unpacked size:      "
        f"{report.total_catalog_estimated_installed_bytes / (1024**3):.2f} GB"
    )
    print(f"Free disk space on volume:         {report.free_disk_bytes / (1024**3):.2f} GB")
    print(f"Configured storage budget:         {report.configured_budget_bytes / (1024**3):.2f} GB")
    return 0


def _cmd_install_recommended(
    languages_csv: str | None,
    budget_gb: float | None,
    dry_run: bool,
) -> int:
    """Select and install recommended bidirectional models within the storage budget."""
    settings = get_settings()
    effective_budget = budget_gb if budget_gb is not None else settings.model_storage_budget_gb
    target_langs: list[str] | None = None
    if languages_csv:
        target_langs = []
        for raw_code in languages_csv.split(","):
            stripped = raw_code.strip()
            if not stripped:
                continue
            valid_code = _validate_cli_lang_code(stripped, "--languages")
            if valid_code is None:
                return 1
            target_langs.append(valid_code)

    catalog = ModelCatalogService(default_budget_gb=effective_budget)
    report = catalog.audit_catalog(
        refresh_index=True,
        probe_remote_sizes=True,
        budget_gb=effective_budget,
    )
    selected = catalog.select_packages_for_budget(
        report,
        target_languages=target_langs,
    )

    if not selected:
        print("All candidate models for the requested languages/budget are already installed.")
        return 0

    est_new_bytes = sum(p.estimated_installed_bytes for p in selected)
    dl_new_bytes = sum(p.download_size_bytes for p in selected)
    print(
        f"Planned installation: {len(selected)} package(s) | "
        f"Download: {dl_new_bytes / (1024**2):.2f} MB | "
        f"Estimated disk after install: "
        f"{(report.installed_disk_bytes + est_new_bytes) / (1024**2):.2f} MB / "
        f"{report.configured_budget_bytes / (1024**2):.2f} MB budget"
    )
    for entry in selected:
        print(
            f"  + {entry.from_code} ({entry.from_name}) -> "
            f"{entry.to_code} ({entry.to_name}) [v{entry.package_version}, "
            f"~{entry.download_size_bytes / (1024**2):.2f} MB]"
        )

    if dry_run:
        print("Dry-run complete. No packages were downloaded.")
        return 0

    pairs_to_install = [(p.from_code, p.to_code) for p in selected]
    results = catalog.install_selected_packages(
        pairs_to_install,
        budget_gb=effective_budget,
        probe_remote_sizes=False,
    )

    failures = [r for r in results if r.status == "failed"]
    installed_ok = [r for r in results if r.status == "installed"]
    print(
        f"Summary: {len(installed_ok)} installed, "
        f"{len(failures)} failed out of {len(results)} planned package(s)."
    )
    return 1 if failures else 0


def _cmd_install(from_code: str, to_code: str) -> int:
    """Download and install a specific language pair from the official Argos index."""
    norm_from = _validate_cli_lang_code(from_code, "--from")
    norm_to = _validate_cli_lang_code(to_code, "--to")
    if norm_from is None or norm_to is None:
        return 1
    if norm_from == norm_to:
        print(
            f"Error: Source and target language codes cannot be identical ('{norm_from}').",
            file=sys.stderr,
        )
        return 1

    installed = [
        pkg
        for pkg in argos_package.get_installed_packages()
        if getattr(pkg, "type", "translate") == "translate"
        and str(getattr(pkg, "from_code", "")).strip().lower() == norm_from
        and str(getattr(pkg, "to_code", "")).strip().lower() == norm_to
    ]
    if installed:
        print(f"Model '{norm_from} -> {norm_to}' is already installed.")
        return 0

    print("Updating Argos Translate package index...")
    argos_package.update_package_index()
    available = argos_package.get_available_packages()

    matching = next(
        (
            pkg
            for pkg in available
            if getattr(pkg, "type", "translate") == "translate"
            and str(getattr(pkg, "from_code", "")).strip().lower() == norm_from
            and str(getattr(pkg, "to_code", "")).strip().lower() == norm_to
        ),
        None,
    )
    if matching is None:
        print(
            f"Error: No direct Argos Translate package found for '{norm_from} -> {norm_to}'.",
            file=sys.stderr,
        )
        return 1

    print(f"Downloading and installing package '{norm_from} -> {norm_to}'...")
    download_path = Path(matching.download())
    if download_path.exists():
        is_safe, err_msg = verify_safe_argos_zip(download_path)
        if not is_safe:
            print(f"Error: {err_msg}", file=sys.stderr)
            return 1

    argos_package.install_from_path(download_path)
    print(f"Successfully installed '{norm_from} -> {norm_to}'.")
    return 0


def _cmd_install_file(file_path: str) -> int:
    """Install a local .argosmodel archive without network access."""
    if not file_path or "\x00" in file_path:
        print("Error: Invalid file path provided.", file=sys.stderr)
        return 1

    path = Path(file_path).expanduser().resolve()
    if not path.exists() or not path.is_file():
        print(f"Error: File not found: {path}", file=sys.stderr)
        return 1

    is_safe, err_msg = verify_safe_argos_zip(path)
    if not is_safe:
        print(f"Error: {err_msg}", file=sys.stderr)
        return 1

    argos_package.install_from_path(path)
    print(f"Successfully installed model package from '{path.name}'.")
    return 0


def _cmd_uninstall(from_code: str, to_code: str) -> int:
    """Uninstall a locally installed translation package."""
    norm_from = _validate_cli_lang_code(from_code, "--from")
    norm_to = _validate_cli_lang_code(to_code, "--to")
    if norm_from is None or norm_to is None:
        return 1

    installed = [
        pkg
        for pkg in argos_package.get_installed_packages()
        if getattr(pkg, "type", "translate") == "translate"
        and str(getattr(pkg, "from_code", "")).strip().lower() == norm_from
        and str(getattr(pkg, "to_code", "")).strip().lower() == norm_to
    ]
    if not installed:
        print(
            f"Error: No installed model found for '{norm_from} -> {norm_to}'.",
            file=sys.stderr,
        )
        return 1

    for pkg in installed:
        argos_package.uninstall(pkg)
    print(f"Successfully uninstalled '{norm_from} -> {norm_to}'.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the model management CLI."""
    parser = argparse.ArgumentParser(
        prog="queidiomaes-models",
        description="Manage local Argos Translate language models for queidiomaes.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser(
        "list-installed",
        help="List all locally installed translation models (offline).",
    )

    avail_parser = subparsers.add_parser(
        "list-available",
        help="Query the remote Argos index and list downloadable translation pairs.",
    )
    avail_parser.add_argument("--from", dest="from_code", help="Filter by source language code.")
    avail_parser.add_argument("--to", dest="to_code", help="Filter by target language code.")

    report_parser = subparsers.add_parser(
        "catalog-report",
        help="Audit the official Argos catalog and display package counts and storage metrics.",
    )
    report_parser.add_argument(
        "--probe-sizes",
        action="store_true",
        help="Probe remote download URLs via HTTP HEAD to calculate exact archive byte sizes.",
    )
    report_parser.add_argument(
        "--budget-gb",
        type=float,
        default=None,
        help="Override storage budget in GB for report comparison.",
    )

    install_parser = subparsers.add_parser(
        "install",
        help="Download and install a specific direct translation model pair.",
    )
    install_parser.add_argument(
        "--from",
        dest="from_code",
        required=True,
        help="Source language code (e.g., es).",
    )
    install_parser.add_argument(
        "--to",
        dest="to_code",
        required=True,
        help="Target language code (e.g., en).",
    )

    rec_parser = subparsers.add_parser(
        "install-recommended",
        help="Install high-coverage bidirectional models within the configured storage budget.",
    )
    rec_parser.add_argument(
        "--languages",
        default=None,
        help="Comma-separated priority language codes (e.g., es,fr,de,it,pt,ca,nl).",
    )
    rec_parser.add_argument(
        "--budget-gb",
        type=float,
        default=None,
        help="Maximum storage budget in GB (defaults to MODEL_STORAGE_BUDGET_GB=5.0).",
    )
    rec_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Calculate and display the installation plan without downloading files.",
    )

    file_parser = subparsers.add_parser(
        "install-file",
        help="Install a translation model from a local .argosmodel file (offline).",
    )
    file_parser.add_argument("path", help="Path to the .argosmodel package file.")

    uninstall_parser = subparsers.add_parser(
        "uninstall",
        help="Remove a locally installed translation model pair.",
    )
    uninstall_parser.add_argument(
        "--from",
        dest="from_code",
        required=True,
        help="Source language code (e.g., es).",
    )
    uninstall_parser.add_argument(
        "--to",
        dest="to_code",
        required=True,
        help="Target language code (e.g., en).",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point for the model management CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "list-installed":
            return _cmd_list_installed()
        if args.command == "list-available":
            return _cmd_list_available(args.from_code, args.to_code)
        if args.command == "catalog-report":
            return _cmd_catalog_report(args.probe_sizes, args.budget_gb)
        if args.command == "install":
            return _cmd_install(args.from_code, args.to_code)
        if args.command == "install-recommended":
            return _cmd_install_recommended(args.languages, args.budget_gb, args.dry_run)
        if args.command == "install-file":
            return _cmd_install_file(args.path)
        if args.command == "uninstall":
            return _cmd_uninstall(args.from_code, args.to_code)
    except Exception as exc:
        print(f"Error executing '{args.command}': {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
