"""High-level translation service coordinating validation, auto-detection, and route execution."""

from __future__ import annotations

from typing import Any

from queidiomaes.core.config import Settings, get_settings
from queidiomaes.core.exceptions import (
    InsufficientTextForDetectionError,
    NoTranslationModelsInstalledError,
    TranslationPairNotAvailableError,
    UnsupportedLanguageCodeError,
)
from queidiomaes.schemas.common import LanguageInfo, WarningInfo
from queidiomaes.schemas.health import TranslationComponentHealth
from queidiomaes.schemas.languages import TranslationLanguagesResponse, TranslationPairInfo
from queidiomaes.schemas.translation import TranslateResponse
from queidiomaes.services.detection import LanguageDetectionService
from queidiomaes.services.translation.argos_engine import ArgosTranslationEngine
from queidiomaes.services.translation.base import TranslationEngine
from queidiomaes.utils.language_names import (
    get_language_name,
    get_language_name_en,
    get_translation_code_candidates,
    is_valid_iso_or_engine_language_code,
)
from queidiomaes.utils.validators import (
    normalize_and_validate_language_code,
    validate_text_input,
)


class TranslationService:
    """Orchestrates language validation, optional source auto-detection, and local translation."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        detection_service: LanguageDetectionService | None = None,
        engine: TranslationEngine | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._detection_service = detection_service or LanguageDetectionService(self._settings)
        self._engine = engine or ArgosTranslationEngine()

    @property
    def engine(self) -> TranslationEngine:
        """Return the underlying translation engine instance."""
        return self._engine

    def _is_known_language(self, code: str) -> bool:
        """Check whether `code` is recognized by ISO 639, langdetect, or installed models."""
        if is_valid_iso_or_engine_language_code(code):
            return True
        if self._detection_service.is_supported_detection_code(code):
            return True
        installed_codes = {
            c
            for pair in self._engine.get_installed_pairs()
            for c in (pair.source_code, pair.target_code)
        }
        return code in installed_codes

    def get_available_translations(self) -> TranslationLanguagesResponse:
        """Return dynamically discovered direct and pivot translation pairs."""
        direct_pairs = self._engine.get_installed_pairs()

        source_map: dict[str, LanguageInfo] = {}
        target_map: dict[str, LanguageInfo] = {}
        all_langs_map: dict[str, LanguageInfo] = {}

        for pair in direct_pairs:
            if pair.source_code not in source_map:
                src_info = LanguageInfo(
                    code=pair.source_code,
                    name=pair.source_name,
                    name_en=pair.source_name_en or get_language_name_en(pair.source_code),
                )
                source_map[pair.source_code] = src_info
                all_langs_map[pair.source_code] = src_info

            if pair.target_code not in target_map:
                tgt_info = LanguageInfo(
                    code=pair.target_code,
                    name=pair.target_name,
                    name_en=pair.target_name_en or get_language_name_en(pair.target_code),
                )
                target_map[pair.target_code] = tgt_info
                all_langs_map[pair.target_code] = tgt_info

        pivot_pairs: list[TranslationPairInfo] = []
        if self._settings.allow_pivot_translation and len(direct_pairs) > 1:
            direct_set = {(p.source_code, p.target_code) for p in direct_pairs}
            for src_code, src_info in source_map.items():
                for tgt_code, tgt_info in target_map.items():
                    if src_code == tgt_code or (src_code, tgt_code) in direct_set:
                        continue
                    route = self._engine.find_best_route(
                        src_code,
                        tgt_code,
                        allow_pivot=True,
                        max_hops=self._settings.max_translation_hops,
                    )
                    if route is not None and not route.is_direct:
                        pivot_pairs.append(
                            TranslationPairInfo(
                                source_code=src_code,
                                source_name=src_info.name,
                                source_name_en=src_info.name_en,
                                target_code=tgt_code,
                                target_name=tgt_info.name,
                                target_name_en=tgt_info.name_en,
                                package_version=None,
                                is_direct=False,
                                route_type="pivot",
                                intermediate_codes=route.intermediate_codes,
                                intermediate_languages=route.intermediate_languages,
                                route_codes=list(route.route_codes),
                                steps_count=route.steps_count,
                                engine=route.engine,
                            )
                        )

        pivot_pairs.sort(key=lambda p: (p.source_code, p.target_code))
        effective_pairs = sorted(
            [*direct_pairs, *pivot_pairs],
            key=lambda p: (p.source_code, p.target_code),
        )

        all_languages = sorted(all_langs_map.values(), key=lambda x: x.code)
        source_languages = sorted(source_map.values(), key=lambda x: x.code)
        target_languages = sorted(target_map.values(), key=lambda x: x.code)
        has_models = len(direct_pairs) > 0

        message = (
            f"{len(direct_pairs)} local translation model package(s) installed "
            f"({len(direct_pairs)} direct pair(s), {len(pivot_pairs)} pivot pair(s), "
            f"{len(effective_pairs)} total available pair(s))."
            if has_models
            else (
                "No local translation models are currently installed. "
                "Install Argos Translate models using "
                "'queidiomaes-models install --from <src> --to <tgt>'."
            )
        )

        return TranslationLanguagesResponse(
            engine=self._engine.engine_name,
            available_engines=[self._engine.engine_name],
            available=has_models,
            allow_pivot_translation=self._settings.allow_pivot_translation,
            installed_models_count=len(direct_pairs),
            translatable_languages_count=len(all_languages),
            direct_pairs_count=len(direct_pairs),
            pivot_pairs_count=len(pivot_pairs),
            total_pairs_count=len(effective_pairs),
            languages=all_languages,
            source_languages=source_languages,
            target_languages=target_languages,
            direct_pairs=direct_pairs,
            pivot_pairs=pivot_pairs,
            pairs=effective_pairs,
            message=message,
        )

    def get_health(self) -> TranslationComponentHealth:
        """Report current health status of the local translation subsystem."""
        engine_loaded = self._engine.is_engine_loaded()
        if not engine_loaded:
            return TranslationComponentHealth(
                status="unavailable",
                available=False,
                engine_loaded=False,
                engine=self._engine.engine_name,
                installed_models_count=0,
                available_pairs_count=0,
                message="Translation engine library is unavailable or failed to initialize.",
            )

        info = self.get_available_translations()
        if info.installed_models_count == 0:
            return TranslationComponentHealth(
                status="no_models_installed",
                available=False,
                engine_loaded=True,
                engine=self._engine.engine_name,
                installed_models_count=0,
                available_pairs_count=0,
                message=(
                    "Translation engine is loaded, but no local translation models "
                    "are installed yet. Language detection operates normally."
                ),
            )

        return TranslationComponentHealth(
            status="operational",
            available=True,
            engine_loaded=True,
            engine=self._engine.engine_name,
            installed_models_count=info.installed_models_count,
            available_pairs_count=info.total_pairs_count,
            message=(
                f"Translation engine is operational with {info.installed_models_count} "
                f"installed model(s) ({info.direct_pairs_count} direct pair(s), "
                f"{info.pivot_pairs_count} pivot pair(s), "
                f"{info.total_pairs_count} total available pair(s))."
            ),
        )

    def translate(
        self,
        text: Any,
        target_language: Any,
        source_language: Any = None,
    ) -> TranslateResponse:
        """Validate inputs, optionally auto-detect source language, and translate text locally."""
        validated_text = validate_text_input(
            text,
            min_length=self._settings.min_text_length,
            max_length=self._settings.max_text_length,
        )

        normalized_target = normalize_and_validate_language_code(
            target_language,
            field_name="target_language",
        )
        if not self._is_known_language(normalized_target):
            raise UnsupportedLanguageCodeError(
                language_code=normalized_target,
                message=(
                    f"Target language code '{normalized_target}' does not correspond "
                    "to a recognized language."
                ),
                field="target_language",
            )

        warnings: list[WarningInfo] = []
        detection_confidence: float | None = None

        if source_language is not None and str(source_language).strip() != "":
            normalized_source = normalize_and_validate_language_code(
                source_language,
                field_name="source_language",
            )
            if not self._is_known_language(normalized_source):
                raise UnsupportedLanguageCodeError(
                    language_code=normalized_source,
                    message=(
                        f"Source language code '{normalized_source}' does not correspond "
                        "to a recognized language."
                    ),
                    field="source_language",
                )
            source_detected_automatically = False
        else:
            detection_result = self._detection_service.detect_language(validated_text)
            if (
                detection_result.detection_status == "undetermined"
                or detection_result.language_code is None
            ):
                raise InsufficientTextForDetectionError(
                    "No se puede determinar con seguridad el idioma de origen porque el texto "
                    "es demasiado corto o ambiguo. Selecciona manualmente el idioma de origen "
                    "para traducir."
                )
            normalized_source = detection_result.language_code
            detection_confidence = detection_result.confidence
            warnings = list(detection_result.warnings)
            source_detected_automatically = True

        if not self._engine.has_installed_models():
            raise NoTranslationModelsInstalledError()

        src_candidates = set(get_translation_code_candidates(normalized_source))
        tgt_candidates = set(get_translation_code_candidates(normalized_target))
        is_same_language = (normalized_source == normalized_target) or bool(
            src_candidates & tgt_candidates
            and normalized_source.split("-")[0] == normalized_target.split("-")[0]
            and normalized_source in tgt_candidates
        )

        source_name = get_language_name(normalized_source)
        source_name_en = get_language_name_en(normalized_source)
        target_name = get_language_name(normalized_target)
        target_name_en = get_language_name_en(normalized_target)

        source_info = LanguageInfo(
            code=normalized_source,
            name=source_name,
            name_en=source_name_en,
        )
        target_info = LanguageInfo(
            code=normalized_target,
            name=target_name,
            name_en=target_name_en,
        )

        if is_same_language:
            return TranslateResponse(
                original_text=validated_text,
                translated_text=validated_text,
                source_language=source_info,
                source_language_code=normalized_source,
                source_language_name=source_name,
                source_language_name_en=source_name_en,
                target_language=target_info,
                target_language_code=normalized_target,
                target_language_name=target_name,
                target_language_name_en=target_name_en,
                source_detected_automatically=source_detected_automatically,
                detection_confidence=detection_confidence,
                is_direct_translation=False,
                is_pivot_translation=False,
                is_identity_translation=True,
                route_type="identity",
                intermediate_languages=[],
                route_codes=[normalized_source],
                steps_count=0,
                engine=self._engine.engine_name,
                warnings=warnings,
                info="Source and target languages are identical; original text was preserved.",
            )

        route = self._engine.find_best_route(
            normalized_source,
            normalized_target,
            allow_pivot=self._settings.allow_pivot_translation,
            max_hops=self._settings.max_translation_hops,
        )
        if route is None:
            installed_pairs = self._engine.get_installed_pairs()
            avail_info = self.get_available_translations()
            available_targets = sorted(
                {p.target_code for p in avail_info.pairs if p.source_code in src_candidates}
            )
            all_pair_labels = [f"{p.source_code}->{p.target_code}" for p in installed_pairs]
            raise TranslationPairNotAvailableError(
                source_code=normalized_source,
                target_code=normalized_target,
                available_targets_for_source=available_targets,
                installed_pairs=all_pair_labels,
            )

        translated_text = self._engine.translate_text(
            validated_text,
            normalized_source,
            normalized_target,
            allow_pivot=self._settings.allow_pivot_translation,
            max_hops=self._settings.max_translation_hops,
        )

        intermediate_langs = route.intermediate_languages
        is_pivot = not route.is_direct
        if is_pivot:
            pivot_labels = ", ".join(
                f"{lang.name} / {lang.name_en} ({lang.code})" for lang in intermediate_langs
            )
            warnings.append(
                WarningInfo(
                    code="PIVOT_TRANSLATION_USED",
                    message=(
                        f"Indirect translation performed in {route.steps_count} steps via "
                        f"intermediate language(s): {pivot_labels}. Minor stylistic or nuance "
                        "loss may occur compared to a direct model."
                    ),
                )
            )
            route_chain_str = " -> ".join(route.route_codes)
            info_msg = (
                f"Translated via intermediate pivot route ({route_chain_str}) "
                f"from {source_name} ({normalized_source}"
                f"{', auto-detected' if source_detected_automatically else ''}) "
                f"to {target_name} ({normalized_target})."
            )
        else:
            info_msg = (
                f"Translated directly from {source_name} ({normalized_source}, auto-detected) "
                f"to {target_name} ({normalized_target})."
                if source_detected_automatically
                else (
                    f"Translated directly from {source_name} ({normalized_source}) "
                    f"to {target_name} ({normalized_target})."
                )
            )

        return TranslateResponse(
            original_text=validated_text,
            translated_text=translated_text,
            source_language=source_info,
            source_language_code=normalized_source,
            source_language_name=source_name,
            source_language_name_en=source_name_en,
            target_language=target_info,
            target_language_code=normalized_target,
            target_language_name=target_name,
            target_language_name_en=target_name_en,
            source_detected_automatically=source_detected_automatically,
            detection_confidence=detection_confidence,
            is_direct_translation=route.is_direct,
            is_pivot_translation=is_pivot,
            is_identity_translation=False,
            route_type=route.route_type,
            intermediate_languages=intermediate_langs,
            route_codes=list(route.route_codes),
            steps_count=route.steps_count,
            engine=self._engine.engine_name,
            warnings=warnings,
            info=info_msg,
        )
