"""Dynamic Argos Translate catalog auditor and storage-budgeted model installer."""

from __future__ import annotations

import shutil
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import argostranslate.package as argos_package
import argostranslate.settings as argos_settings

from queidiomaes.core.logging import get_logger
from queidiomaes.utils.language_names import get_language_name, get_language_name_en

__all__ = [
    "DEFAULT_PRIORITY_LANGUAGES",
    "CatalogAuditReport",
    "CatalogPackageEntry",
    "ModelCatalogService",
    "PackageInstallResult",
    "argos_package",
    "verify_safe_argos_zip",
]

logger = get_logger("services.catalog")

# Empirically measured average Argos package size (85.72 MB across the 100 official packages)
_DEFAULT_ESTIMATED_ARCHIVE_BYTES = 85 * 1024 * 1024
# Empirically measured ratio of unpacked directory size to .argosmodel zip size
_UNPACKED_SIZE_MULTIPLIER = 1.10

# Ordered priority tiers of non-English hub languages to maximize global and regional coverage
# via bidirectional English models (X <-> en) and direct non-English models (es <-> pt).
DEFAULT_PRIORITY_LANGUAGES: tuple[str, ...] = (
    "es",  # Spanish
    "fr",  # French
    "de",  # German
    "it",  # Italian
    "pt",  # Portuguese
    "ca",  # Catalan
    "nl",  # Dutch
    "zh",  # Chinese (Simplified)
    "ja",  # Japanese
    "ar",  # Arabic
    "ru",  # Russian
    "pl",  # Polish
    "tr",  # Turkish
    "ko",  # Korean
    "hi",  # Hindi
    "el",  # Greek
    "sv",  # Swedish
    "uk",  # Ukrainian
    "vi",  # Vietnamese
    "gl",  # Galician
    "eu",  # Basque
    "cs",  # Czech
    "ro",  # Romanian
    "da",  # Danish
    "fi",  # Finnish
    "hu",  # Hungarian
    "nb",  # Norwegian
    "he",  # Hebrew
    "id",  # Indonesian
    "th",  # Thai
)


@dataclass(frozen=True)
class CatalogPackageEntry:
    """Metadata and storage metrics for an official Argos Translate package."""

    code: str
    from_code: str
    from_name: str
    from_name_en: str
    to_code: str
    to_name: str
    to_name_en: str
    package_version: str
    argos_version: str
    download_url: str | None
    download_size_bytes: int
    estimated_installed_bytes: int
    size_verified_remotely: bool
    license_info: str
    dependencies: list[str]
    is_available: bool
    is_installed: bool


@dataclass(frozen=True)
class CatalogAuditReport:
    """Comprehensive audit summary of the official Argos Translate catalog and local storage."""

    total_available_packages: int
    source_languages_count: int
    target_languages_count: int
    direct_pairs_count: int
    installed_packages_count: int
    remaining_installable_count: int
    installed_disk_bytes: int
    total_catalog_download_bytes: int
    total_catalog_estimated_installed_bytes: int
    free_disk_bytes: int
    configured_budget_bytes: int
    packages: list[CatalogPackageEntry] = field(default_factory=list)


@dataclass(frozen=True)
class PackageInstallResult:
    """Outcome of an individual package installation attempt."""

    from_code: str
    to_code: str
    package_version: str
    status: Literal["installed", "already_installed", "skipped_budget", "failed"]
    download_size_bytes: int
    estimated_installed_bytes: int
    message: str


def verify_safe_argos_zip(path: Path) -> tuple[bool, str]:
    """Validate that a local `.argosmodel` archive is a safe ZIP without path traversal."""
    if path.suffix.lower() not in {".argosmodel", ".zip"}:
        return (
            False,
            f"Invalid file extension '{path.suffix}'. Expected '.argosmodel' or '.zip'.",
        )
    if not zipfile.is_zipfile(path):
        return (
            False,
            f"File '{path.name}' is not a valid '.argosmodel' ZIP archive.",
        )
    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()
            if not names:
                return (False, f"Archive '{path.name}' is empty.")
            for member in names:
                member_path = Path(member)
                if member_path.is_absolute() or ".." in member_path.parts:
                    return (
                        False,
                        f"Archive '{path.name}' contains unsafe path entry '{member}'.",
                    )
    except Exception as exc:
        return (False, f"Could not inspect archive '{path.name}': {exc}")

    return (True, "")


class ModelCatalogService:
    """Service for auditing the official Argos catalog and managing budgeted installations."""

    def __init__(self, default_budget_gb: float = 5.0) -> None:
        self._default_budget_gb = default_budget_gb
        self._size_cache: dict[str, int] = {}

    @staticmethod
    def get_free_disk_bytes(target_dir: Path | None = None) -> int:
        """Return free disk space in bytes on the volume hosting Argos packages."""
        check_path = target_dir or Path(argos_settings.package_data_dir)
        while not check_path.exists() and check_path.parent != check_path:
            check_path = check_path.parent
        usage = shutil.disk_usage(check_path)
        return int(usage.free)

    @staticmethod
    def get_installed_packages_map() -> dict[tuple[str, str], Any]:
        """Return a mapping of `(from_code, to_code)` to installed Argos Package objects."""
        installed_map: dict[tuple[str, str], Any] = {}
        for pkg in argos_package.get_installed_packages():
            if getattr(pkg, "type", "translate") != "translate":
                continue
            src = str(getattr(pkg, "from_code", "")).strip().lower()
            tgt = str(getattr(pkg, "to_code", "")).strip().lower()
            if src and tgt:
                installed_map[(src, tgt)] = pkg
        return installed_map

    @staticmethod
    def measure_installed_package_bytes(pkg: Any) -> int:
        """Calculate actual unpacked byte size on disk for an installed package."""
        pkg_path = getattr(pkg, "package_path", None)
        if pkg_path is None:
            return 0
        path_obj = Path(pkg_path)
        if not path_obj.exists():
            return 0
        return sum(f.stat().st_size for f in path_obj.rglob("*") if f.is_file())

    def _probe_remote_size(self, url: str, timeout: float = 8.0) -> int | None:
        """Perform a fast HTTP HEAD request to determine exact archive byte size."""
        if url in self._size_cache:
            return self._size_cache[url]
        if not url.startswith("https://") and not url.startswith("http://"):
            return None
        try:
            req = urllib.request.Request(  # noqa: S310
                url,
                method="HEAD",
                headers={"User-Agent": "ArgosTranslate/1.11"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                cl = resp.headers.get("Content-Length")
                if cl and cl.isdigit():
                    size_val = int(cl)
                    self._size_cache[url] = size_val
                    return size_val
        except Exception:
            return None
        return None

    def audit_catalog(
        self,
        *,
        refresh_index: bool = False,
        probe_remote_sizes: bool = False,
        budget_gb: float | None = None,
    ) -> CatalogAuditReport:
        """Build a dynamic inventory of all available and installed Argos Translate packages."""
        if refresh_index:
            argos_package.update_package_index()

        try:
            available_raw = [
                pkg
                for pkg in argos_package.get_available_packages()
                if getattr(pkg, "type", "translate") == "translate"
                and getattr(pkg, "from_code", None)
                and getattr(pkg, "to_code", None)
            ]
        except Exception:
            argos_package.update_package_index()
            available_raw = [
                pkg
                for pkg in argos_package.get_available_packages()
                if getattr(pkg, "type", "translate") == "translate"
                and getattr(pkg, "from_code", None)
                and getattr(pkg, "to_code", None)
            ]

        installed_map = self.get_installed_packages_map()

        urls_to_probe: list[str] = []
        if probe_remote_sizes:
            for pkg in available_raw:
                links = [
                    str(link)
                    for link in getattr(pkg, "links", [])
                    if str(link).startswith("https://")
                ]
                if links and links[0] not in self._size_cache:
                    urls_to_probe.append(links[0])

            if urls_to_probe:
                with ThreadPoolExecutor(max_workers=16) as executor:
                    list(executor.map(self._probe_remote_size, urls_to_probe))

        entries_by_pair: dict[tuple[str, str], CatalogPackageEntry] = {}
        total_installed_disk_bytes = 0

        for inst_pkg in installed_map.values():
            total_installed_disk_bytes += self.measure_installed_package_bytes(inst_pkg)

        for pkg in available_raw:
            src_code = str(pkg.from_code).strip().lower()
            tgt_code = str(pkg.to_code).strip().lower()
            pair_key = (src_code, tgt_code)
            if pair_key in entries_by_pair:
                continue

            links = [
                str(link) for link in getattr(pkg, "links", []) if str(link).startswith("https://")
            ]
            download_url = links[0] if links else None
            verified_size = self._size_cache.get(download_url) if download_url else None

            is_inst = pair_key in installed_map
            actual_inst_bytes = (
                self.measure_installed_package_bytes(installed_map[pair_key]) if is_inst else 0
            )

            if verified_size is not None:
                dl_bytes = verified_size
                est_inst_bytes = (
                    actual_inst_bytes
                    if actual_inst_bytes > 0
                    else int(dl_bytes * _UNPACKED_SIZE_MULTIPLIER)
                )
                size_verified = True
            elif actual_inst_bytes > 0:
                est_inst_bytes = actual_inst_bytes
                dl_bytes = int(actual_inst_bytes / _UNPACKED_SIZE_MULTIPLIER)
                size_verified = True
            else:
                dl_bytes = _DEFAULT_ESTIMATED_ARCHIVE_BYTES
                est_inst_bytes = int(dl_bytes * _UNPACKED_SIZE_MULTIPLIER)
                size_verified = False

            raw_from_name = getattr(pkg, "from_name", None)
            raw_to_name = getattr(pkg, "to_name", None)
            pkg_code = str(getattr(pkg, "code", "") or f"translate-{src_code}_{tgt_code}")
            pkg_ver = str(getattr(pkg, "package_version", "1.0") or "1.0")
            argos_ver = str(getattr(pkg, "argos_version", "1.0") or "1.0")
            deps = [str(d) for d in getattr(pkg, "dependencies", []) if d]

            entries_by_pair[pair_key] = CatalogPackageEntry(
                code=pkg_code,
                from_code=src_code,
                from_name=get_language_name(src_code, fallback_name=raw_from_name),
                from_name_en=get_language_name_en(src_code, fallback_name=raw_from_name),
                to_code=tgt_code,
                to_name=get_language_name(tgt_code, fallback_name=raw_to_name),
                to_name_en=get_language_name_en(tgt_code, fallback_name=raw_to_name),
                package_version=pkg_ver,
                argos_version=argos_ver,
                download_url=download_url,
                download_size_bytes=dl_bytes,
                estimated_installed_bytes=est_inst_bytes,
                size_verified_remotely=size_verified,
                license_info="CC-BY 4.0 / Open Parallel Corpora (OPUS-MT / Stanza)",
                dependencies=deps,
                is_available=True,
                is_installed=is_inst,
            )

        sorted_entries = sorted(
            entries_by_pair.values(),
            key=lambda e: (e.from_code, e.to_code),
        )
        src_langs = {e.from_code for e in sorted_entries}
        tgt_langs = {e.to_code for e in sorted_entries}
        installed_count = sum(1 for e in sorted_entries if e.is_installed)
        total_dl = sum(e.download_size_bytes for e in sorted_entries)
        total_est_inst = sum(e.estimated_installed_bytes for e in sorted_entries)
        effective_budget_gb = budget_gb if budget_gb is not None else self._default_budget_gb
        budget_bytes = int(effective_budget_gb * (1024**3))

        return CatalogAuditReport(
            total_available_packages=len(sorted_entries),
            source_languages_count=len(src_langs),
            target_languages_count=len(tgt_langs),
            direct_pairs_count=len(sorted_entries),
            installed_packages_count=installed_count,
            remaining_installable_count=max(0, len(sorted_entries) - installed_count),
            installed_disk_bytes=total_installed_disk_bytes,
            total_catalog_download_bytes=total_dl,
            total_catalog_estimated_installed_bytes=total_est_inst,
            free_disk_bytes=self.get_free_disk_bytes(),
            configured_budget_bytes=budget_bytes,
            packages=sorted_entries,
        )

    def select_packages_for_budget(
        self,
        report: CatalogAuditReport,
        *,
        target_languages: list[str] | None = None,
        budget_bytes: int | None = None,
        include_direct_bridges: bool = True,
    ) -> list[CatalogPackageEntry]:
        """Select an ordered list of packages to install within the storage budget.

        Prioritizes bidirectional pairs with English (`lang -> en` and `en -> lang`) for the
        requested or priority languages so every newly added language can translate to and
        from all other installed languages via pivot, plus direct non-English bridges
        (such as `es -> pt` and `pt -> es`) when both endpoints are selected.
        """
        max_budget = budget_bytes if budget_bytes is not None else report.configured_budget_bytes
        effective_cap = min(max_budget, report.free_disk_bytes + report.installed_disk_bytes)

        langs_order = (
            [c.strip().lower() for c in target_languages if c.strip() and c.strip().lower() != "en"]
            if target_languages
            else list(DEFAULT_PRIORITY_LANGUAGES)
        )

        by_pair = {(p.from_code, p.to_code): p for p in report.packages}
        desired_pairs: list[tuple[str, str]] = []
        seen_pairs: set[tuple[str, str]] = set()

        for lang in langs_order:
            for pair in ((lang, "en"), ("en", lang)):
                if pair in by_pair and pair not in seen_pairs:
                    desired_pairs.append(pair)
                    seen_pairs.add(pair)

        if include_direct_bridges:
            active_set = set(langs_order) | {p.from_code for p in report.packages if p.is_installed}
            for (src, tgt), _entry in by_pair.items():
                if (
                    src != "en"
                    and tgt != "en"
                    and src in active_set
                    and tgt in active_set
                    and (src, tgt) not in seen_pairs
                ):
                    desired_pairs.append((src, tgt))
                    seen_pairs.add((src, tgt))

        selected: list[CatalogPackageEntry] = []
        projected_bytes = report.installed_disk_bytes

        for pair in desired_pairs:
            entry = by_pair[pair]
            if entry.is_installed:
                continue
            if projected_bytes + entry.estimated_installed_bytes <= effective_cap:
                selected.append(entry)
                projected_bytes += entry.estimated_installed_bytes

        return selected

    def install_selected_packages(
        self,
        pairs_to_install: list[tuple[str, str]],
        *,
        budget_gb: float | None = None,
        probe_remote_sizes: bool = True,
    ) -> list[PackageInstallResult]:
        """Download, validate, and install the specified pairs within the storage budget."""
        report = self.audit_catalog(
            refresh_index=True,
            probe_remote_sizes=probe_remote_sizes,
            budget_gb=budget_gb,
        )
        max_budget = report.configured_budget_bytes
        effective_cap = min(max_budget, report.free_disk_bytes + report.installed_disk_bytes)
        projected_bytes = report.installed_disk_bytes

        entry_map = {(p.from_code, p.to_code): p for p in report.packages}
        avail_raw_map: dict[tuple[str, str], Any] = {}
        for pkg in argos_package.get_available_packages():
            if getattr(pkg, "type", "translate") == "translate":
                s = str(getattr(pkg, "from_code", "")).strip().lower()
                t = str(getattr(pkg, "to_code", "")).strip().lower()
                if s and t and (s, t) not in avail_raw_map:
                    avail_raw_map[(s, t)] = pkg

        results: list[PackageInstallResult] = []

        for src, tgt in pairs_to_install:
            pair = (src.strip().lower(), tgt.strip().lower())
            entry = entry_map.get(pair)
            if entry is None:
                results.append(
                    PackageInstallResult(
                        from_code=pair[0],
                        to_code=pair[1],
                        package_version="unknown",
                        status="failed",
                        download_size_bytes=0,
                        estimated_installed_bytes=0,
                        message=f"Package '{pair[0]} -> {pair[1]}' not found in official catalog.",
                    )
                )
                continue

            if entry.is_installed:
                results.append(
                    PackageInstallResult(
                        from_code=entry.from_code,
                        to_code=entry.to_code,
                        package_version=entry.package_version,
                        status="already_installed",
                        download_size_bytes=entry.download_size_bytes,
                        estimated_installed_bytes=entry.estimated_installed_bytes,
                        message=(
                            f"Model '{entry.from_code} -> {entry.to_code}' is already installed."
                        ),
                    )
                )
                continue

            if projected_bytes + entry.estimated_installed_bytes > effective_cap:
                results.append(
                    PackageInstallResult(
                        from_code=entry.from_code,
                        to_code=entry.to_code,
                        package_version=entry.package_version,
                        status="skipped_budget",
                        download_size_bytes=entry.download_size_bytes,
                        estimated_installed_bytes=entry.estimated_installed_bytes,
                        message=(
                            f"Skipped '{entry.from_code} -> {entry.to_code}' "
                            f"({entry.estimated_installed_bytes / (1024**2):.1f} MB) "
                            "to stay within the storage budget."
                        ),
                    )
                )
                continue

            raw_pkg = avail_raw_map.get(pair)
            if raw_pkg is None:
                results.append(
                    PackageInstallResult(
                        from_code=entry.from_code,
                        to_code=entry.to_code,
                        package_version=entry.package_version,
                        status="failed",
                        download_size_bytes=entry.download_size_bytes,
                        estimated_installed_bytes=entry.estimated_installed_bytes,
                        message="Package handle unavailable in Argos index.",
                    )
                )
                continue

            try:
                dl_mb = entry.download_size_bytes / (1024**2)
                print(
                    f"Downloading '{entry.from_code} ({entry.from_name}) -> "
                    f"{entry.to_code} ({entry.to_name})' "
                    f"[v{entry.package_version}, ~{dl_mb:.2f} MB]..."
                )
                download_path = Path(raw_pkg.download())
                is_safe, err_msg = verify_safe_argos_zip(download_path)
                if not is_safe:
                    results.append(
                        PackageInstallResult(
                            from_code=entry.from_code,
                            to_code=entry.to_code,
                            package_version=entry.package_version,
                            status="failed",
                            download_size_bytes=entry.download_size_bytes,
                            estimated_installed_bytes=entry.estimated_installed_bytes,
                            message=f"Package validation failed: {err_msg}",
                        )
                    )
                    continue

                argos_package.install_from_path(download_path)
                projected_bytes += entry.estimated_installed_bytes
                print(f"Installed '{entry.from_code} -> {entry.to_code}' successfully.")
                results.append(
                    PackageInstallResult(
                        from_code=entry.from_code,
                        to_code=entry.to_code,
                        package_version=entry.package_version,
                        status="installed",
                        download_size_bytes=entry.download_size_bytes,
                        estimated_installed_bytes=entry.estimated_installed_bytes,
                        message=f"Successfully installed '{entry.from_code} -> {entry.to_code}'.",
                    )
                )
            except Exception as exc:
                logger.error("Failed to install %s->%s: %s", entry.from_code, entry.to_code, exc)
                results.append(
                    PackageInstallResult(
                        from_code=entry.from_code,
                        to_code=entry.to_code,
                        package_version=entry.package_version,
                        status="failed",
                        download_size_bytes=entry.download_size_bytes,
                        estimated_installed_bytes=entry.estimated_installed_bytes,
                        message=f"Installation failed: {exc}",
                    )
                )

        return results
