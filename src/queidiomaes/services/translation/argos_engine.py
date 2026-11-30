"""Local offline translation engine backed by Argos Translate."""

from __future__ import annotations

from typing import Any

from queidiomaes.core.exceptions import (
    NoTranslationModelsInstalledError,
    TranslationEngineError,
    TranslationPairNotAvailableError,
)
from queidiomaes.core.logging import get_logger
from queidiomaes.schemas.languages import TranslationPairInfo
from queidiomaes.services.translation.base import TranslationEngine
from queidiomaes.utils.language_names import (
    get_language_name,
    get_language_name_en,
    get_translation_code_candidates,
)

logger = get_logger("services.translation.argos")


class ArgosTranslationEngine(TranslationEngine):
    """Argos Translate implementation of TranslationEngine.

    Inspects locally installed packages without making any network requests.
    Supports both direct 1-hop packages and verified multi-hop pivot routes.
    """

    def __init__(self) -> None:
        self._last_package_signature: tuple[tuple[str, str, str], ...] | None = None

    @property
    def engine_name(self) -> str:
        return "argostranslate"

    def _import_argos(self) -> tuple[Any, Any]:
        """Safely import argostranslate.package and argostranslate.translate."""
        try:
            import argostranslate.package as argos_package
            import argostranslate.translate as argos_translate

            return argos_package, argos_translate
        except Exception as exc:
            logger.error("Argos Translate import failed: %s", exc.__class__.__name__)
            raise TranslationEngineError(
                "Local translation engine (Argos Translate) is not available in this environment.",
                status_code=503,
            ) from exc

    def is_engine_loaded(self) -> bool:
        """Return True if argostranslate modules can be imported and queried."""
        try:
            argos_package, _ = self._import_argos()
            argos_package.get_installed_packages()
            return True
        except Exception:
            return False

    def _fetch_raw_translate_packages(self) -> list[Any]:
        """Return installed Argos packages filtered to type == 'translate'."""
        argos_package, argos_translate = self._import_argos()
        try:
            packages = argos_package.get_installed_packages()
        except Exception as exc:
            logger.error("Failed to read installed Argos packages: %s", exc.__class__.__name__)
            raise TranslationEngineError(
                "Could not inspect installed translation models.",
                status_code=503,
            ) from exc

        translate_packages: list[Any] = []
        signature_items: list[tuple[str, str, str]] = []

        for pkg in packages:
            pkg_type = getattr(pkg, "type", "translate")
            from_code = getattr(pkg, "from_code", None)
            to_code = getattr(pkg, "to_code", None)
            version = str(getattr(pkg, "package_version", "") or "")
            if pkg_type == "translate" and from_code and to_code:
                translate_packages.append(pkg)
                signature_items.append((str(from_code), str(to_code), version))

        current_signature = tuple(sorted(signature_items))
        if self._last_package_signature != current_signature:
            cache_clear = getattr(
                getattr(argos_translate, "get_installed_languages", None),
                "cache_clear",
                None,
            )
            if callable(cache_clear):
                cache_clear()
            self._last_package_signature = current_signature

        return translate_packages

    def get_installed_pairs(self) -> list[TranslationPairInfo]:
        """Return all directly installed (1-hop) translation model pairs."""
        try:
            packages = self._fetch_raw_translate_packages()
        except TranslationEngineError:
            return []

        seen: set[tuple[str, str]] = set()
        pairs: list[TranslationPairInfo] = []

        for pkg in packages:
            src_code = str(pkg.from_code).strip().lower()
            tgt_code = str(pkg.to_code).strip().lower()
            if (src_code, tgt_code) in seen:
                continue
            seen.add((src_code, tgt_code))

            raw_from_name = getattr(pkg, "from_name", None)
            raw_to_name = getattr(pkg, "to_name", None)
            version = getattr(pkg, "package_version", None)
            version_str = str(version).strip() if version else None

            pairs.append(
                TranslationPairInfo(
                    source_code=src_code,
                    source_name=get_language_name(src_code, fallback_name=raw_from_name),
                    source_name_en=get_language_name_en(src_code, fallback_name=raw_from_name),
                    target_code=tgt_code,
                    target_name=get_language_name(tgt_code, fallback_name=raw_to_name),
                    target_name_en=get_language_name_en(tgt_code, fallback_name=raw_to_name),
                    package_version=version_str,
                    is_direct=True,
                    route_type="direct",
                    intermediate_codes=[],
                    intermediate_languages=[],
                    route_codes=[src_code, tgt_code],
                    steps_count=1,
                    engine=self.engine_name,
                )
            )

        pairs.sort(key=lambda p: (p.source_code, p.target_code))
        return pairs

    def has_installed_models(self) -> bool:
        """Return True when at least one translation package is installed."""
        return len(self.get_installed_pairs()) > 0

    def translate_text(
        self,
        text: str,
        source_code: str,
        target_code: str,
        *,
        allow_pivot: bool = False,
        max_hops: int = 2,
    ) -> str:
        """Execute offline translation along the best verified direct or pivot route."""
        installed_pairs = self.get_installed_pairs()
        if not installed_pairs:
            raise NoTranslationModelsInstalledError()

        route = self.find_best_route(
            source_code,
            target_code,
            allow_pivot=allow_pivot,
            max_hops=max_hops,
        )
        if route is None:
            src_candidates = set(get_translation_code_candidates(source_code))
            available_targets = sorted(
                {p.target_code for p in installed_pairs if p.source_code in src_candidates}
            )
            all_pair_labels = [f"{p.source_code}->{p.target_code}" for p in installed_pairs]
            raise TranslationPairNotAvailableError(
                source_code=source_code,
                target_code=target_code,
                available_targets_for_source=available_targets,
                installed_pairs=all_pair_labels,
            )

        _, argos_translate = self._import_argos()

        try:
            installed_langs = {
                lang.code.strip().lower(): lang
                for lang in argos_translate.get_installed_languages()
            }

            current_text = text
            route_chain = route.route_codes
            for idx in range(len(route_chain) - 1):
                seg_src = route_chain[idx]
                seg_tgt = route_chain[idx + 1]
                from_lang = installed_langs.get(seg_src)
                to_lang = installed_langs.get(seg_tgt)
                if from_lang is None or to_lang is None:
                    raise TranslationPairNotAvailableError(
                        source_code=seg_src,
                        target_code=seg_tgt,
                    )

                step_translation = from_lang.get_translation(to_lang)
                if step_translation is None:
                    raise TranslationPairNotAvailableError(
                        source_code=seg_src,
                        target_code=seg_tgt,
                    )

                current_text = step_translation.translate(current_text)
                if not isinstance(current_text, str):
                    raise TranslationEngineError(
                        "Translation engine returned a non-string result "
                        f"at step {seg_src}->{seg_tgt}."
                    )

            return current_text
        except (
            NoTranslationModelsInstalledError,
            TranslationPairNotAvailableError,
            TranslationEngineError,
        ):
            raise
        except Exception as exc:
            logger.error("Argos Translate execution error: %s", exc.__class__.__name__)
            raise TranslationEngineError() from exc
