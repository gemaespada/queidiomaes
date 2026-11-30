"""Abstract base interface and route planning structures for pluggable translation engines."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from typing import Literal

from queidiomaes.schemas.common import LanguageInfo
from queidiomaes.schemas.languages import TranslationPairInfo
from queidiomaes.utils.language_names import (
    get_language_name,
    get_language_name_en,
    get_translation_code_candidates,
)


@dataclass(frozen=True)
class ResolvedTranslationRoute:
    """Represents a verified direct or multi-hop pivot route between two languages."""

    source_code: str
    target_code: str
    route_codes: tuple[str, ...]
    is_direct: bool
    package_version: str | None = None
    engine: str = "argostranslate"

    @property
    def intermediate_codes(self) -> list[str]:
        """Return ordered intermediate language codes (empty for direct 1-hop routes)."""
        return list(self.route_codes[1:-1]) if len(self.route_codes) > 2 else []

    @property
    def intermediate_languages(self) -> list[LanguageInfo]:
        """Return full LanguageInfo objects for each intermediate pivot language."""
        return [
            LanguageInfo(
                code=code,
                name=get_language_name(code),
                name_en=get_language_name_en(code),
            )
            for code in self.intermediate_codes
        ]

    @property
    def steps_count(self) -> int:
        """Return the number of neural translation hops (1 for direct, 2+ for pivot)."""
        return max(0, len(self.route_codes) - 1)

    @property
    def route_type(self) -> Literal["direct", "pivot"]:
        """Return 'direct' for 1-hop routes and 'pivot' for multi-hop routes."""
        return "direct" if self.is_direct else "pivot"


class TranslationEngine(ABC):
    """Contract for any local or pluggable translation engine implementation."""

    @property
    @abstractmethod
    def engine_name(self) -> str:
        """Return the identifier of the translation engine (e.g., 'argostranslate')."""

    @abstractmethod
    def is_engine_loaded(self) -> bool:
        """Return True if the underlying engine library is importable and operational."""

    @abstractmethod
    def get_installed_pairs(self) -> list[TranslationPairInfo]:
        """Return all currently installed direct (1-hop) translation pairs."""

    @abstractmethod
    def has_installed_models(self) -> bool:
        """Return True if at least one translation model package is installed locally."""

    def find_best_route(
        self,
        source_code: str,
        target_code: str,
        *,
        allow_pivot: bool = True,
        max_hops: int = 2,
    ) -> ResolvedTranslationRoute | None:
        """Find the shortest valid translation route using installed direct models.

        Prioritizes direct 1-hop models whenever available. When no direct model exists
        and `allow_pivot=True`, searches for the shortest valid multi-hop path (up to
        `max_hops`, preferring English 'en' as the intermediate hub and preventing cycles).
        """
        direct_pairs = self.get_installed_pairs()
        if not direct_pairs:
            return None

        direct_map: dict[tuple[str, str], TranslationPairInfo] = {
            (p.source_code, p.target_code): p for p in direct_pairs
        }
        adjacency: dict[str, list[str]] = {}
        for src, tgt in direct_map:
            adjacency.setdefault(src, []).append(tgt)

        # Sort neighbors so 'en' is preferred first as intermediate hub, then alphabetically
        for src_key in adjacency:
            adjacency[src_key].sort(key=lambda code: (0 if code == "en" else 1, code))

        src_candidates = get_translation_code_candidates(source_code)
        tgt_candidates = get_translation_code_candidates(target_code)
        tgt_set = set(tgt_candidates)

        # 1. Always prioritize a direct 1-hop installed model first
        for src_cand in src_candidates:
            for tgt_cand in tgt_candidates:
                if (src_cand, tgt_cand) in direct_map:
                    pair_info = direct_map[(src_cand, tgt_cand)]
                    return ResolvedTranslationRoute(
                        source_code=src_cand,
                        target_code=tgt_cand,
                        route_codes=(src_cand, tgt_cand),
                        is_direct=True,
                        package_version=pair_info.package_version,
                        engine=self.engine_name,
                    )

        if not allow_pivot or max_hops < 2:
            return None

        # 2. Breadth-first search (BFS) for shortest cycle-free pivot route up to max_hops
        queue: deque[tuple[str, ...]] = deque()
        for src_cand in src_candidates:
            if src_cand in adjacency:
                queue.append((src_cand,))

        while queue:
            current_path = queue.popleft()
            current_hops = len(current_path) - 1
            if current_hops >= max_hops:
                continue

            last_node = current_path[-1]
            for neighbor in adjacency.get(last_node, ()):
                if neighbor in current_path:
                    # Strictly avoid cycles
                    continue
                next_path = (*current_path, neighbor)
                if neighbor in tgt_set and len(next_path) >= 3:
                    return ResolvedTranslationRoute(
                        source_code=next_path[0],
                        target_code=neighbor,
                        route_codes=next_path,
                        is_direct=False,
                        package_version=None,
                        engine=self.engine_name,
                    )
                if len(next_path) - 1 < max_hops:
                    queue.append(next_path)

        return None

    def resolve_installed_pair(
        self,
        source_code: str,
        target_code: str,
        *,
        allow_pivot: bool = False,
        max_hops: int = 2,
    ) -> tuple[str, str] | None:
        """Check whether `(source_code, target_code)` can be translated by installed models."""
        route = self.find_best_route(
            source_code,
            target_code,
            allow_pivot=allow_pivot,
            max_hops=max_hops,
        )
        if route is None:
            return None
        return (route.source_code, route.target_code)

    @abstractmethod
    def translate_text(
        self,
        text: str,
        source_code: str,
        target_code: str,
        *,
        allow_pivot: bool = False,
        max_hops: int = 2,
    ) -> str:
        """Translate `text` from `source_code` to `target_code` using installed models."""
